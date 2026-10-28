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
             "location": {"name": "Remote - US"}, "content": "&lt;p&gt;C++ and Python. 1 year of experience.&lt;/p&gt;"},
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
    assert filters.title_ok("Data Entry Clerk", CFG)
    assert filters.title_ok("Data Entry Specialist", CFG)
    j = job("Data Entry Clerk")
    s = llm.template_summary(PROFILE, j, ["SQL"], games=False)
    assert "game" not in s.lower() and guard.is_honest(s, PROFILE)


def test_non_game_summary_has_no_game_claims():
    s = llm.template_summary(PROFILE, job("Software Engineer"), ["Python"], games=False)
    assert "game" not in s.lower() and "Play NYC" not in s


def test_tableau_is_a_gap_not_a_claim():
    _, _, gaps, _ = scoring.score_job(job("Data Analyst", desc="SQL, Tableau and Excel required."), PROFILE)
    assert "tableau" in gaps and "excel" not in gaps


def test_entry_level_only():
    LOOSE = dict(CFG, entry_in_title=False)   # description-based mode (the old behavior)
    def e(title, desc=""):
        return filters.entry_level_ok(job(title, desc=desc), LOOSE)
    assert e("Associate Software Engineer")
    assert e("Software Engineer", "Recent graduates welcome. 0-2 years of experience.")
    assert e("Software Engineer", "1 year of experience with Python")
    assert e("Data Entry Clerk")
    assert not e("Software Engineer II")
    assert not e("Software Engineer, Platform", "Build services at scale.")
    assert not e("Junior Engineer", "Requires 5 years of experience")
    assert filters.entry_level_ok(job("Software Engineer, Platform"), dict(CFG, entry_level_only=False))


def test_remote_only():
    def j(loc, desc=""):
        return Job("Co", "Software Engineer", loc, "u", desc, "1")
    assert filters.remote_us_ok(j("Remote - US"))
    assert filters.remote_us_ok(j("Remote"))
    assert filters.remote_us_ok(j("United States", "This role is fully remote."))
    assert not filters.remote_us_ok(j("United States", "Hybrid, 3 days in office."))
    assert not filters.remote_us_ok(j("Remote - UK"))
    assert not filters.remote_us_ok(j("Remote, Canada"))
    assert not filters.remote_us_ok(j("New York, NY"))
    cfg = dict(CFG, remote_only=True)
    assert filters.where_ok(j("Remote - US"), cfg) and not filters.where_ok(j("New York, NY"), cfg)


def test_work_mode_and_priority():
    cfg = dict(CFG, include_relocation=True, remote_only=False)
    def j(loc, desc=""):
        return Job("Co", "Software Engineer", loc, "u", desc, "1")
    assert filters.work_mode(j("Remote - US"), cfg) == "remote"
    assert filters.work_mode(j("New York, NY"), cfg) == "local"
    assert filters.work_mode(j("San Mateo, CA, United States"), cfg) == "relocate"
    assert filters.work_mode(j("Remote - UK"), cfg) == "no"
    assert filters.work_mode(j("United States", "This role is fully remote."), cfg) == "remote"
    assert filters.where_ok(j("New York, NY"), cfg)
    assert not filters.where_ok(j("New York, NY"), dict(cfg, remote_only=True))


def test_entry_in_title_strict():
    cfg = dict(CFG, entry_in_title=True, title_entry_keywords=[
        "new grad", "entry level", "entry-level", "junior", "associate", "engineer i", "graduate"])
    def e(title, desc=""):
        return filters.entry_level_ok(job(title, desc=desc), cfg)
    assert e("Software Engineer, New Grad 2027")
    assert e("Junior Gameplay Engineer")
    assert e("Entry-Level Software Developer")
    assert e("Software Engineer I")
    assert e("Associate Software Engineer")
    # description says entry level, but the title does not: dropped in strict mode
    assert not e("Software Engineer, Platform", desc="This is an entry level role for new grads")
    assert not e("Software Engineer II")
    assert not e("Junior Engineer", desc="requires 5 years of experience")
