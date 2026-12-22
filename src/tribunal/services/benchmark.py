"""Real labelled claims (AVeriTeC dev set), fetched when asked for and never stored in the repo.

AVeriTeC is licensed CC-BY-NC-4.0: use it for study and evaluation, not commercially.
"""
from __future__ import annotations

import random
from datetime import datetime
from functools import lru_cache
from urllib.parse import urlsplit

import httpx

from ..adapters.http import ProviderError
from ..core.text import registrable_domain

URL = "https://huggingface.co/chenxwh/AVeriTeC/resolve/main/data/dev.json"
LABEL_MAP = {"Supported": "supported", "Refuted": "contradicted",
             "Conflicting Evidence/Cherrypicking": "disputed", "Not Enough Evidence": "not_enough_evidence"}
SEED = 13


def parse(rows: object) -> list[dict]:
    if not isinstance(rows, list):
        raise ProviderError("averiTeC", "unexpected file shape")
    usable = [r for r in rows if isinstance(r, dict) and r.get("label") in LABEL_MAP
              and isinstance(r.get("claim"), str) and r["claim"].strip()]
    if not usable:
        raise ProviderError("averiTeC", "no usable claims in the file")
    return usable


@lru_cache(maxsize=1)
def load(client: httpx.Client) -> tuple[dict, ...]:
    try:
        response = client.get(URL, timeout=30, follow_redirects=True)
        response.raise_for_status()
        rows = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise ProviderError("averiTeC", "could not download the test claims") from exc
    return tuple(parse(rows))


def sample(rows: list[dict] | tuple[dict, ...], per_class: int, seed: int = SEED) -> list[dict]:
    """A balanced, repeatable sample, interleaved so a run stopped early is still balanced."""
    rng = random.Random(seed)
    groups = []
    for label in LABEL_MAP:
        pool = [r for r in rows if r.get("label") == label]
        rng.shuffle(pool)
        groups.append(pool[:per_class])
    return [r for group in zip(*groups) for r in group]


def cutoff(row: dict) -> str | None:
    try:
        return datetime.strptime(row.get("claim_date") or "", "%d-%m-%Y").strftime("%Y-%m-%d")
    except ValueError:
        return None


def leakage_domains(row: dict, fact_check_domains: list[str]) -> tuple[str, ...]:
    """Sites that would hand over the answer: fact-checkers and the claim's own origin."""
    excluded = list(fact_check_domains)
    for key in ("fact_checking_article", "original_claim_url"):
        url = row.get(key) or ""
        domain = registrable_domain(url) if urlsplit(url).scheme else ""
        if domain and domain != "archive.org":
            excluded.append(domain)
    return tuple(dict.fromkeys(excluded))
