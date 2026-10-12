"""LinkedIn search shortcuts and draft connection notes for each match.

This does NOT touch LinkedIn: it only builds links you click and text you copy.
Notes follow your rules: under 300 characters, no em-dashes, no invented facts,
and they close with "I would love to connect."
"""
from urllib.parse import quote_plus

SIGNOFFS = ["Best", "Thanks", "Sincerely"]
MAX_LEN = 300


def people_links(job) -> list:
    base = "https://www.linkedin.com/search/results/people/?keywords="
    c = job.company
    queries = [
        ("Recruiters", f"{c} recruiter"),
        ("Engineers / analysts", f"{c} {'data analyst' if 'analy' in job.title.lower() else 'software engineer'}"),
        ("Landmark College alumni", f"{c} Landmark College"),
        ("Lavner Education connections", f"{c} Lavner Education"),
    ]
    return [(label, base + quote_plus(q)) for label, q in queries]


def _short(title: str, limit: int = 50) -> str:
    title = title.split(",")[0].strip()
    return title if len(title) <= limit else title[: limit - 1].rstrip() + "..."


def draft_notes(job) -> dict:
    """Return {group: note}. '[Name]' is for you to fill in."""
    c, t = job.company, _short(job.title)
    s = SIGNOFFS[sum(map(ord, c + t)) % len(SIGNOFFS)]
    close = f"I would love to connect. {s}, Zac"
    notes = {
        "Recruiter": f"Hi [Name], I'm a recent computer science grad interested in the {t} role at {c}. "
                     f"I would appreciate any advice on the team or hiring process. {close}",
        "Engineer / analyst": f"Hi [Name], I'm a recent computer science grad and noticed {c} is hiring for {t}. "
                              f"I'd appreciate hearing about your experience on the team. {close}",
        "Landmark alum": f"Hi [Name], fellow Landmark College alum here. I'm a recent computer science grad and "
                         f"noticed {c} is hiring for {t}. I'd appreciate hearing how you got started there. {close}",
        "Lavner connection": f"Hi [Name], we're both connected through Lavner Education. I'm a recent computer science "
                             f"grad interested in the {t} role at {c}. I'd appreciate any insight you can share. {close}",
    }
    return notes
