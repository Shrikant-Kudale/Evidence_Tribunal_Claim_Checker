"""split -> search -> rank -> judge -> adjudicate."""
from __future__ import annotations

import time
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Callable, Protocol

from ..adapters.http import ProviderError
from ..adapters.search import SearchHit
from ..core.engine import Rules, adjudicate, attach_judgments, cluster_sources, combine, counterfactuals
from ..core.text import best_excerpt, bm25_rank, containment, registrable_domain, shingles
from ..schemas.domain import (CheckResult, Confidence, Passage, Ruling, StageTiming, SubClaimResult,
                              Verdict)
from .ai_service import AIService


class Searcher(Protocol):
    def search(self, query: str, limit: int) -> tuple[list[SearchHit], str, str | None]: ...


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _unchecked(reason: str) -> Ruling:
    return Ruling(verdict=Verdict.COULD_NOT_CHECK, confidence=Confidence.LOW, rule="R0-failure", reason=reason)


class Pipeline:
    def __init__(self, search: Searcher, ai: AIService, rules: Rules, strong_domains: list[str],
                 retrieval: dict, now: Callable[[], str] = _utc_now) -> None:
        self._search, self._ai, self._rules = search, ai, rules
        self._strong, self._cfg, self._now = strong_domains, retrieval, now

    def run(self, claim: str) -> CheckResult:
        timings: list[StageTiming] = []
        notes: list[str] = []
        providers: dict[str, str] = {}

        @contextmanager
        def timed(stage: str):
            start = time.perf_counter()
            try:
                yield
            finally:
                timings.append(StageTiming(stage=stage, ms=round((time.perf_counter() - start) * 1000, 2)))

        with timed("split"):
            parts, providers["split"], note = self._ai.split(claim, int(self._cfg["max_subclaims"]))
        notes += [note] if note else []

        found: list[tuple[str, str, list[Passage], str | None, bool]] = []
        with timed("search_and_rank"):
            for number, (text, query) in enumerate(parts, start=1):
                try:
                    hits, providers["search"], warning = self._search.search(query, int(self._cfg["results_per_search"]))
                except ProviderError as exc:
                    found.append((text, query, [], f"Search failed: {exc.reason}.", False))
                    continue
                degraded = bool(warning and "failed" in warning)
                if warning and warning not in notes:
                    notes.append(warning)
                if self._cfg.get("second_search") and providers["search"] != "wikipedia" and providers["search"] != "fixture":
                    hits = hits + self._more(f"{text[:300]} fact check")
                found.append((text, query, self._passages(number, text, hits, len(parts)), None, degraded))

        batches = [(text, passages) for text, _, passages, _, _ in found if passages]
        judgments, judge_error = [], None
        with timed("judge"):
            if batches:
                try:
                    judgments, providers["judge"] = self._ai.judge(batches)
                except ProviderError:
                    judge_error = "The language model could not label the sources. Try again shortly."

        results = []
        with timed("adjudicate"):
            for text, query, passages, error, degraded in found:
                error = error or (judge_error if passages else None)
                evidence = attach_judgments(passages, judgments, self._strong, self._rules)
                clusters = cluster_sources(evidence, self._rules)
                if error:
                    ruling, flips = _unchecked(error), []
                else:
                    ruling, flips = adjudicate(clusters, self._rules), counterfactuals(clusters, self._rules)
                    if degraded and ruling.verdict is Verdict.NOT_ENOUGH:
                        ruling = _unchecked("Web search failed, and the fallback source alone is not enough.")
                results.append(SubClaimResult(text=text, query=query, ruling=ruling, evidence=evidence,
                                              clusters=clusters, flips=flips, error=error))
            verdict, confidence, reason = combine([r.ruling for r in results])

        return CheckResult(id=uuid.uuid4().hex[:12], claim=claim, checked_at=self._now(), verdict=verdict,
                           confidence=confidence, reason=reason, subclaims=results, timings=timings,
                           providers=providers, notes=notes)

    def _more(self, query: str) -> list[SearchHit]:
        """The extra search is a bonus: if it fails, the first search still counts."""
        try:
            hits, provider, _ = self._search.search(query, int(self._cfg["results_per_search"]))
        except ProviderError:
            return []
        return hits if provider != "wikipedia" else []

    def _passages(self, number: int, statement: str, hits: list[SearchHit], statements: int) -> list[Passage]:
        """Rank pages, prefer different sites with different text, and keep the relevant part of each."""
        wanted = int(self._cfg["passages_per_subclaim"])
        limit = int(self._cfg["passage_chars"])
        budget = self._cfg.get("judge_char_budget")
        if budget:
            limit = min(limit, int(budget) // (wanted * max(statements, 1)))
        unique = list({h.url: h for h in hits}.values())
        order = bm25_rank(statement, [f"{h.title} {h.text}" for h in unique],
                          float(self._cfg["bm25_k1"]), float(self._cfg["bm25_b"]))
        first, rest, domains, seen = [], [], set(), []
        for i in order:
            domain, words = registrable_domain(unique[i].url), shingles(unique[i].text, self._rules.shingle_words)
            if domain in domains or any(containment(words, other) >= self._rules.containment for other in seen):
                rest.append(i)
                continue
            first.append(i)
            domains.add(domain)
            seen.append(words)
        return [Passage(id=f"s{number}p{rank}", url=unique[i].url[:2000], title=unique[i].title[:300],
                        text=best_excerpt(statement, unique[i].text, limit))
                for rank, i in enumerate((first + rest)[:wanted], start=1)]
