"""Fetch jobs from public applicant-tracking-system job board APIs (no API key needed)."""
import html
import re
import requests

from .models import Job

TIMEOUT = 30
HEADERS = {"User-Agent": "gamejob-agent/0.1 (personal job search)"}


def _clean(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def fetch_greenhouse(name: str, slug: str, session=requests) -> list:
    url = f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true"
    r = session.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    jobs = []
    for j in r.json().get("jobs", []):
        jobs.append(Job(
            company=name,
            title=j.get("title", ""),
            location=(j.get("location") or {}).get("name", ""),
            url=j.get("absolute_url", ""),
            description=_clean(j.get("content", "")),
            job_id=str(j.get("id", "")),
        ))
    return jobs


def fetch_lever(name: str, slug: str, session=requests) -> list:
    url = f"https://api.lever.co/v0/postings/{slug}?mode=json"
    r = session.get(url, headers=HEADERS, timeout=TIMEOUT)
    r.raise_for_status()
    jobs = []
    for j in r.json():
        cats = j.get("categories") or {}
        jobs.append(Job(
            company=name,
            title=j.get("text", ""),
            location=cats.get("location", "") or "",
            url=j.get("hostedUrl", ""),
            description=_clean(j.get("descriptionPlain") or j.get("description", "")),
            job_id=str(j.get("id", "")),
        ))
    return jobs


FETCHERS = {"greenhouse": fetch_greenhouse, "lever": fetch_lever}


def fetch_all(companies: list, session=requests):
    """Return (jobs, errors). A bad slug never stops the run."""
    jobs, errors = [], []
    for c in companies:
        fetch = FETCHERS.get(c["ats"])
        if not fetch:
            errors.append(f"{c['name']}: unknown ats '{c['ats']}'")
            continue
        try:
            jobs.extend(fetch(c["name"], c["slug"], session))
        except Exception as e:  # network error, 404 for a wrong slug, bad JSON
            errors.append(f"{c['name']} ({c['ats']}/{c['slug']}): {e}")
    return jobs, errors
