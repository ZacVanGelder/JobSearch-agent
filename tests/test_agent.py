import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import yaml

from gamejobs import filters, guard, llm, main, resume, scoring, sources
from gamejobs.models import Job

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config.yaml").read_text())
PROFILE = yaml.safe_load((ROOT / "profile.yaml").read_text())


def job(title, loc="Remote", desc=""):
    return Job("TestCo", title, loc, "https://x/1", desc, "1")


def test_title_filter():
    assert filters.title_ok("Associate Software Engineer", CFG)
    assert not filters.title_ok("Senior Software Engineer", CFG)
    assert not filters.title_ok("Engineering Manager", CFG)
    assert not filters.title_ok("Product Designer", CFG)


def test_location_filter():
    assert filters.location_ok("New York, NY", CFG)
    assert filters.location_ok("Remote - US", CFG)
    assert not filters.location_ok("San Mateo, CA, United States", CFG)


def test_years_filter():
    assert filters.years_required("Requires 5+ years of experience in C++") == 5
    assert filters.years_required("We have been around for 10 years") == 0


def test_scoring_matches_and_gaps():
    j = job("Junior Gameplay Engineer", desc="C++ and Python required. Unity and Kubernetes a plus.")
    score, matched, gaps, _ = scoring.score_job(j, PROFILE)
    assert "C++" in matched and "Python" in matched
    assert "unity" in gaps and "kubernetes" in gaps
    assert score > 35


def test_java_does_not_match_javascript():
    _, matched, _, _ = scoring.score_job(job("Engineer", desc="Strong JavaScript skills"), PROFILE)
    assert "JavaScript" in matched and "Java" not in matched


def test_2027_flag():
    _, _, _, flags = scoring.score_job(job("[2027] Software Engineer, Early Career"), PROFILE)
    assert any("2027" in f for f in flags)


def test_guard_blocks_unsupported_claims():
    assert not guard.is_honest("Experienced with Unity and Kubernetes", PROFILE)
    assert guard.is_honest("Experienced with Python and C++", PROFILE)


def test_template_summary_is_honest():
    s = llm.template_summary(PROFILE, job("x"), ["C++", "Python"])
    assert guard.is_honest(s, PROFILE)


def test_resume_is_one_page(tmp_path):
    p = resume.build_resume(PROFILE, llm.template_summary(PROFILE, job("x"), ["C++"]), ["C++"], tmp_path / "r.docx")
    assert p.exists()
    pdf = resume.to_pdf(p)
    if pdf:  # only checked when LibreOffice is installed
        import subprocess
        out = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
        import re
        assert re.search(r"Pages:\s+1\s", out)


class FakeResp:
    def __init__(self, data, status=200):
        self._d, self.status_code = data, status
    def json(self): return self._d
    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeSession:
    def get(self, url, **kw):
        if "badslug" in url:
            return FakeResp({}, 404)
        return FakeResp({"jobs": [
            {"id": 1, "title": "Junior Gameplay Engineer", "absolute_url": "https://x/1",
             "location": {"name": "New York, NY"}, "content": "&lt;p&gt;C++ and Python. 1 year of experience.&lt;/p&gt;"},
            {"id": 2, "title": "Senior Engine Programmer", "absolute_url": "https://x/2",
             "location": {"name": "Remote"}, "content": "C++"},
        ]})


def test_fetch_survives_bad_slug():
    jobs, errors = sources.fetch_all(
        [{"name": "A", "ats": "greenhouse", "slug": "ok"}, {"name": "B", "ats": "greenhouse", "slug": "badslug"}],
        FakeSession())
    assert len(jobs) == 2 and len(errors) == 1


def test_end_to_end_dry_run(tmp_path, monkeypatch):
    cfg = dict(CFG); cfg["companies"] = [{"name": "A", "ats": "greenhouse", "slug": "ok"}]
    monkeypatch.setattr(main, "load_yaml", lambda n: cfg if n == "config.yaml" else PROFILE)
    matches, errors = main.run(dry_run=True, out_dir=tmp_path, session=FakeSession())
    assert [m.job.title for m in matches] == ["Junior Gameplay Engineer"]
    assert errors == []


def test_label_address():
    from gamejobs import digest
    assert digest.label_address("zac@gmail.com", "jobsearch") == "zac+jobsearch@gmail.com"
    assert digest.label_address("zac+x@gmail.com", "jobsearch") == "zac+x@gmail.com"
    assert digest.label_address("zac@gmail.com", "") == "zac@gmail.com"


def test_location_class():
    cfg = dict(CFG, include_relocation=True)
    assert filters.location_class("New York, NY", cfg) == "local"
    assert filters.location_class("San Mateo, CA, United States", cfg) == "relocate"
    assert filters.location_class("London, United Kingdom", cfg) == "no"
    assert filters.location_class("San Mateo, CA, United States", dict(CFG, include_relocation=False)) == "no"


def test_data_analyst_title_passes_and_summary_is_honest():
    assert filters.title_ok("Data Analyst", CFG)
    assert filters.title_ok("Business Analytics Associate", CFG)
    j = job("Data Analyst")
    s = llm.template_summary(PROFILE, j, ["SQL"], games=False)
    assert "game" not in s.lower() and guard.is_honest(s, PROFILE)


def test_non_game_summary_has_no_game_claims():
    s = llm.template_summary(PROFILE, job("Software Engineer"), ["Python"], games=False)
    assert "game" not in s.lower() and "Play NYC" not in s


def test_tableau_is_a_gap_not_a_claim():
    _, _, gaps, _ = scoring.score_job(job("Data Analyst", desc="SQL, Tableau and Excel required."), PROFILE)
    assert "tableau" in gaps and "excel" not in gaps


def test_outreach_notes_follow_the_rules():
    from gamejobs import outreach
    long = job("Associate Software Engineer, Distributed Systems Platform Infrastructure Team Operations")
    long.company = "Squarespace Incorporated"
    for g, n in outreach.draft_notes(long).items():
        assert len(n) <= 300, (g, len(n))
        assert "\u2014" not in n and "\u2013" not in n
        assert n.endswith("Zac") and "I would love to connect." in n


def test_people_links_are_linkedin_searches():
    from gamejobs import outreach
    links = outreach.people_links(job("Data Analyst"))
    assert len(links) == 4 and all(u.startswith("https://www.linkedin.com/search/results/people/?keywords=") for _, u in links)
