"""How the version 2 cutoffs were chosen, on development seeds only.

    python -m eval.select_rules
"""
from __future__ import annotations

from dataclasses import replace
from itertools import product

from . import _paths  # noqa: F401
from .baselines import FULL, by_rules
from .metrics import summarise
from .simulator import LABELS, make_case

DEV_SEEDS = [101, 102, 103, 104, 105]
GRID = {"duplicate": [(5, 0.6), (4, 0.4), (3, 0.4), (3, 0.5)], "strong_weight": [1.0, 1.5, 2.0, 3.0],
        "conflict_ratio": [0.3, 0.4, 0.5, 0.6, 0.7, 1.0]}


def main() -> None:
    cases = [make_case(seed, i) for seed in DEV_SEEDS for i in range(400)]
    truth = [c.truth.value for c in cases]
    names = [v.value for v in LABELS]
    rows = []
    for (words, overlap), weight, ratio in product(*GRID.values()):
        decide = by_rules(replace(FULL, shingle_words=words, containment=overlap, strong_weight=weight,
                                  conflict_ratio=ratio))
        s = summarise(truth, [decide(c).value for c in cases], names)
        rows.append((s["accuracy"], s["macro_f1"], s["decisive_precision"], words, overlap, weight, ratio))
    print("accuracy macro_f1 decisive_precision | words overlap strong_weight conflict_ratio")
    for row in sorted(rows, reverse=True)[:8]:
        print(row)


if __name__ == "__main__":
    main()
