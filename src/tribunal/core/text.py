"""Deterministic text ranking and duplicate detection. No I/O."""
from __future__ import annotations

import math
import re
from collections import Counter
from urllib.parse import urlsplit

_WORD = re.compile(r"[a-z0-9]+")
_SECOND_LEVEL = {"co", "com", "org", "net", "gov", "ac", "edu", "nic"}


def tokens(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def bm25_rank(query: str, documents: list[str], k1: float = 1.5, b: float = 0.75) -> list[int]:
    """Indexes of documents, most relevant first. Ties keep the original order."""
    docs = [tokens(d) for d in documents]
    if not docs:
        return []
    average = sum(len(d) for d in docs) / len(docs) or 1.0
    frequency = Counter(term for d in docs for term in set(d))
    scores = []
    for doc in docs:
        counts = Counter(doc)
        score = 0.0
        for term in set(tokens(query)):
            if not counts[term]:
                continue
            idf = math.log(1 + (len(docs) - frequency[term] + 0.5) / (frequency[term] + 0.5))
            score += idf * counts[term] * (k1 + 1) / (counts[term] + k1 * (1 - b + b * len(doc) / average))
        scores.append(score)
    return sorted(range(len(docs)), key=lambda i: (-scores[i], i))


def best_excerpt(query: str, text: str, limit: int) -> str:
    """The most query-relevant sentences of a page, in their original order, within the limit."""
    if len(text) <= limit:
        return text
    parts = [p.strip() for p in re.split(r"\s*\[\.\.\.\]\s*|(?<=[.!?])\s+|\n+", text) if p.strip()]
    chosen, used = [], 0
    for index in bm25_rank(query, parts):
        size = len(parts[index]) + 1
        if used + size <= limit:
            chosen.append(index)
            used += size
    return " ".join(parts[i] for i in sorted(chosen)) if chosen else text[:limit]


def shingles(text: str, size: int) -> set[tuple[str, ...]]:
    words = tokens(text)
    if len(words) < size:
        return {tuple(words)} if words else set()
    return {tuple(words[i : i + size]) for i in range(len(words) - size + 1)}


def containment(a: set, b: set) -> float:
    """Shared shingles divided by the smaller set, so a trimmed reprint still matches."""
    if not a or not b:
        return 0.0
    return len(a & b) / min(len(a), len(b))


def registrable_domain(url: str) -> str:
    """news.bbc.co.uk -> bbc.co.uk (a small heuristic, not the public suffix list)."""
    try:
        host = (urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return ""
    labels = host.split(".")
    if len(labels) <= 2:
        return host
    take = 3 if labels[-2] in _SECOND_LEVEL and len(labels[-1]) == 2 else 2
    return ".".join(labels[-take:])


def is_strong(url: str, strong_domains: list[str]) -> bool:
    try:
        host = (urlsplit(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    for entry in strong_domains:
        if entry.startswith("."):
            if host.endswith(entry):
                return True
        elif host == entry or host.endswith("." + entry):
            return True
    return False
