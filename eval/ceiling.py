"""The best any rule could score if it only saw how many strong and other sources took each side."""
from __future__ import annotations

from collections import Counter, defaultdict

from tribunal.core.engine import attach_judgments, cluster_sources
from tribunal.schemas.domain import Stance

from .baselines import FULL
from .metrics import summarise
from .simulator import LABELS, STRONG, Case, make_case


def _features(case: Case) -> tuple:
    clusters = cluster_sources(attach_judgments(case.passages, case.judgments, STRONG, FULL), FULL)
    return tuple(min(3, sum(c.stance is stance and c.strong is strong for c in clusters))
                 for stance in (Stance.SUPPORTS, Stance.REFUTES) for strong in (True, False))


def ceiling(test: list[Case]) -> dict:
    """Learns the most common truth per count pattern from 12,000 separate cases."""
    table: dict[tuple, Counter] = defaultdict(Counter)
    for seed in range(301, 331):
        for index in range(400):
            case = make_case(seed, index)
            table[_features(case)][case.truth] += 1
    predicted = [table[f].most_common(1)[0][0].value if (f := _features(c)) in table else "not_enough_evidence"
                 for c in test]
    return summarise([c.truth.value for c in test], predicted, [v.value for v in LABELS])
