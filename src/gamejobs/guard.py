"""Honesty guard: reject any generated text that claims technology not in the profile."""
import re

from .scoring import KNOWN_TECH


def _find(text: str, term: str) -> bool:
    return re.search(r"(?<![\w+#.])" + re.escape(term.lower()) + r"(?![\w+#])", text.lower()) is not None


def unsupported_claims(text: str, profile: dict) -> list:
    have = {a for al in profile["skills"].values() for a in al}
    return [t for t in KNOWN_TECH if t not in have and _find(text, t)]


def is_honest(text: str, profile: dict) -> bool:
    return not unsupported_claims(text, profile)
