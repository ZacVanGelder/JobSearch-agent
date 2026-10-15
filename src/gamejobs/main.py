import argparse
import csv
import os
from pathlib import Path

import yaml

from . import digest, filters, llm, resume, scoring, sources, state
from .models import Match

ROOT = Path(__file__).resolve().parents[2]


def load_yaml(name: str) -> dict:
    return yaml.safe_load((ROOT / name).read_text())


def run(dry_run: bool = False, send: bool = True, out_dir: Path = None, session=None):
    cfg, profile = load_yaml("config.yaml"), load_yaml("profile.yaml")
    out_dir = Path(out_dir or ROOT / "out")
    seen_path = ROOT / "data" / "seen.json"
    seen = state.load_seen(seen_path)

    kwargs = {"session": session} if session else {}
    jobs, errors = sources.fetch_all(cfg["companies"], **kwargs)
    by_title = [j for j in jobs if filters.title_ok(j.title, cfg)]
    by_loc = [j for j in by_title if filters.where_ok(j, cfg)]
    by_years = [j for j in by_loc if filters.years_required(j.description) <= cfg["max_years_experience"]]
    by_entry = [j for j in by_years if filters.entry_level_ok(j, cfg)]
    candidates = [j for j in by_entry if j.key not in seen]
    stats = (f"Scanned {len(jobs)} postings. Kept {len(by_title)} after title filter, {len(by_loc)} after the {'remote-US' if cfg.get('remote_only') else 'remote/location'} filter, "
             f"{len(by_years)} after experience limit, {len(by_entry)} that look entry level, "
             f"{len(candidates)} not already sent.")

    matches = []
    for j in candidates:
        score, matched, gaps, flags = scoring.score_job(j, profile)
        mode = filters.work_mode(j, cfg)
        if mode == "remote":
            score = min(100, score + cfg.get("remote_bonus", 15))   # remote roles are prioritized
        elif mode == "relocate":
            score = max(0, score - 8)  # roles that need a move rank last
            flags.insert(0, f"Relocation needed ({j.location})")
        good_fit = (len(matched) >= cfg.get("min_matched_skills", 0)
                    and len(gaps) <= cfg.get("max_gaps", 99))
        if score >= cfg["min_score"] and good_fit:
            matches.append(Match(j, score, matched, gaps, flags, mode=mode))
    matches.sort(key=lambda m: m.score, reverse=True)
    matches = matches[: cfg["max_results"]]

    games_by_company = {c["name"]: c.get("games", True) for c in cfg["companies"]}
    attachments = []
    for m in matches:
        games = games_by_company.get(m.job.company, True)
        summary = llm.tailored_summary(profile, m.job, m.matched, games)
        docx_path = resume.build_resume(profile, summary, m.matched, out_dir / resume.resume_filename(m.job), games=games)
        pdf = resume.to_pdf(docx_path)
        m.resume_path = str(pdf or docx_path)
        attachments.append(m.resume_path)

    subject, text, html_body = digest.build_digest(matches, errors, stats)
    print(subject)
    print(text)

    if not dry_run:
        user, pw = os.environ.get("GMAIL_USER"), os.environ.get("GMAIL_APP_PASSWORD")
        if send and user and pw:
            digest.send_digest(user, pw, subject, text, html_body, attachments,
                               tag=cfg.get("email_tag", "jobsearch"), prefix=cfg.get("email_subject_prefix", "[Job Search] "))
            print(f"Emailed digest to {user}")
        elif send:
            print("GMAIL_USER / GMAIL_APP_PASSWORD not set; skipped email.")
        seen |= {m.job.key for m in matches}
        state.save_seen(seen_path, seen)
        log = ROOT / "data" / "matches.csv"
        new = not log.exists()
        with log.open("a", newline="") as f:
            w = csv.writer(f)
            if new:
                w.writerow(["company", "title", "location", "url", "score", "matched", "gaps", "flags"])
            for m in matches:
                w.writerow([m.job.company, m.job.title, m.job.location, m.job.url, m.score,
                            "; ".join(m.matched), "; ".join(m.gaps), "; ".join(m.flags)])
    return matches, errors


def cli():
    ap = argparse.ArgumentParser(description="Find entry-level game-industry roles and tailor resumes.")
    ap.add_argument("--dry-run", action="store_true", help="print matches; no email, no state changes")
    ap.add_argument("--no-email", action="store_true", help="skip the email but still record state")
    args = ap.parse_args()
    run(dry_run=args.dry_run, send=not args.no_email)


if __name__ == "__main__":
    cli()
