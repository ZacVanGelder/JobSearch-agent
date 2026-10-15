import re


def _has_word(text: str, word: str) -> bool:
    return re.search(r"(?<![\w])" + re.escape(word.lower()) + r"(?![\w])", text.lower()) is not None


def title_ok(title: str, cfg: dict) -> bool:
    if any(_has_word(title, w) for w in cfg["title_exclude"]):
        return False
    return any(w.lower() in title.lower() for w in cfg["title_include"])


def location_ok(location: str, cfg: dict) -> bool:
    loc = (location or "").lower()
    return any(_has_word(loc, w) for w in cfg["locations"])


_YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years?|yrs?)", re.I)


def in_us(location: str) -> bool:
    loc = (location or "").lower()
    return any(w in loc for w in ("united states", "usa", "u.s."))


NON_US = ["uk", "united kingdom", "canada", "spain", "india", "ireland", "germany", "france", "europe", "emea",
          "apac", "latam", "mexico", "brazil", "australia", "japan", "china", "poland", "netherlands", "singapore",
          "israel", "argentina", "colombia", "philippines", "portugal", "italy", "sweden", "korea", "taiwan",
          "dublin", "london", "toronto", "vancouver", "berlin", "paris"]
REMOTE_PHRASES = ["fully remote", "100% remote", "remote-first", "remote first", "this role is remote",
                  "remote position", "work from home", "work remotely"]


def remote_us_ok(job) -> bool:
    """True for remote roles a US-based candidate can take."""
    loc = (job.location or "").lower()
    if any(_has_word(loc, w) for w in NON_US):
        return False
    if "remote" in loc:
        return True
    # Location just says the country, but the posting itself says the job is remote.
    return in_us(loc) and any(p in job.description.lower() for p in REMOTE_PHRASES)


def location_class(location: str, cfg: dict) -> str:
    """'local' (NY area / remote), 'relocate' (elsewhere in the US, if allowed), or 'no'."""
    if location_ok(location, cfg):
        return "local"
    if cfg.get("include_relocation") and in_us(location):
        return "relocate"
    return "no"


def years_required(text: str) -> int:
    """Largest 'N years' figure that appears near the word experience."""
    best = 0
    for m in _YEARS.finditer(text):
        window = text[max(0, m.start() - 80): m.end() + 80].lower()
        if "experience" in window:
            best = max(best, int(m.group(1)))
    return best


def years_mentioned(text: str) -> list:
    """Every 'N years' figure that appears near the word experience."""
    out = []
    for m in _YEARS.finditer(text):
        window = text[max(0, m.start() - 80): m.end() + 80].lower()
        if "experience" in window:
            out.append(int(m.group(1)))
    return out


def entry_level_ok(job, cfg: dict) -> bool:
    """Keep only postings that look like a first job.
    Yes if the title or text says entry level / new grad / junior..., or asks for 0-2 years only.
    No if the title carries a level marker (II, III...) or the text asks for more than the limit."""
    if not cfg.get("entry_level_only", True):
        return True
    title, text = job.title.lower(), f"{job.title} {job.description}".lower()
    if any(_has_word(title, w) for w in cfg.get("level_markers", [])):
        return False
    yrs = years_mentioned(job.description)
    if yrs and max(yrs) > cfg["max_years_experience"]:
        return False
    if any(k in text for k in cfg.get("entry_keywords", [])):
        return True
    return bool(yrs) and max(yrs) <= cfg["max_years_experience"]


def where_ok(job, cfg: dict) -> bool:
    if cfg.get("remote_only"):
        return remote_us_ok(job)
    return location_class(job.location, cfg) != "no"


def passes(job, cfg: dict) -> bool:
    if not title_ok(job.title, cfg):
        return False
    if not where_ok(job, cfg):
        return False
    if years_required(job.description) > cfg["max_years_experience"]:
        return False
    return entry_level_ok(job, cfg)
