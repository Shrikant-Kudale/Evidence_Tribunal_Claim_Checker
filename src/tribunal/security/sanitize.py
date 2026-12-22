"""Guards for untrusted text going into prompts and exports."""
from __future__ import annotations


def fence(text: str) -> str:
    """Stop web text from closing or opening the delimiters around it."""
    return text.replace("<", "‹").replace(">", "›")


def csv_safe(value: object) -> str:
    """Neutralise spreadsheet formula injection in exported cells."""
    text = str(value)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text
