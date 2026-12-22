"""Second validation layer: semantic rules that fail closed. No I/O."""
from __future__ import annotations

import math
import re
import unicodedata
from urllib.parse import urlsplit


class ValidationError(ValueError):
    pass


_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_claim(text: object, min_chars: int, max_chars: int) -> str:
    if not isinstance(text, str):
        raise ValidationError("claim must be text")
    cleaned = " ".join(_CONTROL.sub(" ", unicodedata.normalize("NFKC", text)).split())
    if not min_chars <= len(cleaned) <= max_chars:
        raise ValidationError(f"claim length {len(cleaned)} is outside {min_chars}..{max_chars} characters")
    if sum(c.isalpha() for c in cleaned) < 6 or len(cleaned.split()) < 3:
        raise ValidationError("claim needs at least three words that can be checked")
    return cleaned


def require_finite(name: str, value: object, low: float, high: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValidationError(f"{name} must be a number")
    number = float(value)
    if not math.isfinite(number) or not low <= number <= high:
        raise ValidationError(f"{name}={value} is outside {low}..{high}")
    return number


def validate_thresholds(config: dict) -> dict:
    """Refuse to run with impossible cutoffs."""
    require_finite("duplicate.shingle_words", config["duplicate"]["shingle_words"], 2, 20)
    require_finite("duplicate.containment", config["duplicate"]["containment"], 0.05, 1.0)
    require_finite("verdict.min_independent", config["verdict"]["min_independent"], 1, 10)
    require_finite("verdict.strong_weight", config["verdict"]["strong_weight"], 1, 10)
    require_finite("verdict.conflict_ratio", config["verdict"]["conflict_ratio"], 0.05, 1.0)
    require_finite("retrieval.max_subclaims", config["retrieval"]["max_subclaims"], 1, 5)
    require_finite("retrieval.passages_per_subclaim", config["retrieval"]["passages_per_subclaim"], 1, 12)
    require_finite("retrieval.passage_chars", config["retrieval"]["passage_chars"], 100, 3000)
    return config


def is_web_url(url: str) -> bool:
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    return parts.scheme in {"http", "https"} and bool(parts.hostname)


_WORDS = re.compile(r"\w+")


def _words(text: str) -> str:
    return " " + " ".join(_WORDS.findall(unicodedata.normalize("NFKC", text).lower())) + " "


def quote_in_passage(quote: str, passage: str) -> bool:
    """True only if the quoted words appear in the passage, in order and unbroken.

    Case, spacing and punctuation are ignored. A quote shortened with "..." passes only if
    every piece has at least three words and the pieces appear in the same order.
    """
    pieces = [_words(p) for p in re.split(r"\[?(?:\.\.\.|\u2026)\]?", quote) if _WORDS.search(p)]
    if not pieces or any(len(p.split()) < 3 for p in pieces):
        return False
    haystack, position = _words(passage), 0
    for piece in pieces:
        found = haystack.find(piece, position)
        if found < 0:
            return False
        position = found + len(piece) - 1
    return True
