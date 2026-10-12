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


_YEARS = re.compile(r"(\d{1,2})\s*\+?\s*(?:-\s*\d{1,2}\s*)?(?:years|yrs)", re.I)


def in_us(location: str) -> bool:
    loc = (location or "").lower()
    return any(w in loc for w in ("united states", "usa", "u.s."))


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


def passes(job, cfg: dict) -> bool:
    if not title_ok(job.title, cfg):
        return False
    if not location_ok(job.location, cfg):
        return False
    if years_required(job.description) > cfg["max_years_experience"]:
        return False
    return True
