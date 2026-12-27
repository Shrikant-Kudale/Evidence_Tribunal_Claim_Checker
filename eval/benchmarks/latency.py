"""Local CPU latency of the deterministic stages. Network and model time are NOT included.

    python -m eval.benchmarks.latency
"""
from __future__ import annotations

import os
import platform
import statistics
import time
from datetime import date

from .. import _paths  # noqa: F401
from ..run_offline import write
from ..simulator import STRONG, make_case
from tribunal.core.engine import Rules, adjudicate, attach_judgments, cluster_sources, counterfactuals
from tribunal.core.text import bm25_rank
from tribunal.services.scenarios import run_scenario

WARMUP, RUNS = 50, 1000


def percentiles(samples: list[float]) -> dict:
    cuts = statistics.quantiles(samples, n=100)
    return {"p50_ms": round(cuts[49], 4), "p95_ms": round(cuts[94], 4), "p99_ms": round(cuts[98], 4)}


def main() -> None:
    rules = Rules()
    times: dict[str, list[float]] = {k: [] for k in ("BM25 ranking", "Quote check", "Clustering", "Verdict and counterfactuals")}
    whole: list[float] = []
    for i in range(WARMUP + RUNS):
        case = make_case(99, i)
        marks = [time.perf_counter()]
        bm25_rank(case.passages[0].text[:80], [p.text for p in case.passages])
        marks.append(time.perf_counter())
        evidence = attach_judgments(case.passages, case.judgments, STRONG, rules)
        marks.append(time.perf_counter())
        clusters = cluster_sources(evidence, rules)
        marks.append(time.perf_counter())
        adjudicate(clusters, rules)
        counterfactuals(clusters, rules)
        marks.append(time.perf_counter())
        start = time.perf_counter()
        run_scenario("reprint", [], rules, {"max_subclaims": 3, "passage_chars": 600, "bm25_k1": 1.5, "bm25_b": 0.75})
        if i >= WARMUP:
            for key, a, b in zip(times, marks, marks[1:]):
                times[key].append((b - a) * 1000)
            whole.append((time.perf_counter() - start) * 1000)
    write("latency", {
        "meta": {"runs": RUNS, "warmup": WARMUP, "machine": platform.machine(), "cpus": os.cpu_count(),
                 "python": platform.python_version(), "date": date.today().isoformat(),
                 "excluded": "network, web search and language-model time"},
        "stages": {k: percentiles(v) for k, v in times.items()},
        "fixture_pipeline": percentiles(whole),
    })
    for key, value in times.items():
        print(key, percentiles(value))
    print("fixture pipeline", percentiles(whole))


if __name__ == "__main__":
    main()
