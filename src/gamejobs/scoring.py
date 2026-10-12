"""Score a job against the candidate's real skills and flag honest gaps."""
import re

from .filters import years_required

# Technologies a game-industry posting may ask for. If one is in the posting
# and NOT in the profile, it is reported as a gap (never claimed).
KNOWN_TECH = [
    "unity", "unreal", "c#", "golang", "rust", "kotlin", "swift", "typescript", "react",
    "node.js", "aws", "gcp", "azure", "docker", "kubernetes", "kafka", "spark", "graphql",
    "directx", "vulkan", "opengl", "shaders", "perforce", "jenkins", "terraform",
    "machine learning", "llm", "ios", "android", "lua", "php", "ruby", "scala", "mongodb",
    "tableau", "power bi", "looker", "snowflake", "dbt", "pandas", "bigquery", "redshift", "alteryx",
    "redis", "postgres", "mysql", "nosql", "devops", "ci/cd", "agile", "scrum",
]

EARLY_CAREER = ["early career", "new grad", "entry level", "entry-level", "junior",
                "associate", "graduate", "engineer i", "university"]


def _find(text: str, term: str) -> bool:
    return re.search(r"(?<![\w+#.])" + re.escape(term.lower()) + r"(?![\w+#])", text.lower()) is not None


def score_job(job, profile: dict):
    """Return (score 0-100, matched skills, gaps, flags)."""
    text = f"{job.title} {job.description}"
    matched = [name for name, aliases in profile["skills"].items()
               if any(_find(text, a) for a in aliases)]
    have_aliases = {a for al in profile["skills"].values() for a in al}
    gaps = [t for t in KNOWN_TECH if t not in have_aliases and _find(text, t)]

    score = 20 + 9 * len(matched) - 4 * len(gaps)
    title_l = job.title.lower()
    if any(k in title_l for k in EARLY_CAREER):
        score += 20
    elif any(k in text.lower() for k in EARLY_CAREER):
        score += 8
    if _find(text, "bachelor") or _find(text, "computer science"):
        score += 5
    score = max(0, min(100, score))

    flags = []
    low = text.lower()
    m = re.search(r"(?:class of|graduat\w+)[^.]{0,60}(2027|2028)", low) or \
        re.search(r"\[(2027|2028)\]", job.title)
    if m:
        flags.append("May require a 2027+ graduation date (you graduated May 2026) - confirm before applying")
    if "sponsor" in low and ("not" in low or "unable" in low or "cannot" in low):
        flags.append("Mentions visa sponsorship - read the eligibility line")
    yrs = years_required(job.description)
    if yrs:
        flags.append(f"Asks for ~{yrs} year(s) of experience")
    return score, matched, gaps, flags
