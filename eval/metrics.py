"""Accuracy, per-class scores, macro-F1 and bootstrap intervals."""
from __future__ import annotations

import random


def per_class(truth: list[str], predicted: list[str], labels: list[str]) -> dict:
    table = {}
    for label in labels:
        tp = sum(t == label and p == label for t, p in zip(truth, predicted))
        actual = sum(t == label for t in truth)
        claimed = sum(p == label for p in predicted)
        precision = tp / claimed if claimed else 0.0
        recall = tp / actual if actual else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        table[label] = {"precision": round(precision, 3), "recall": round(recall, 3),
                        "f1": round(f1, 3), "support": actual}
    return table


def bootstrap_mean(values: list[float], seed: int = 7, rounds: int = 1000) -> list[float]:
    if not values:
        return [0.0, 0.0]
    rng = random.Random(seed)
    n = len(values)
    means = sorted(sum(rng.choices(values, k=n)) / n for _ in range(rounds))
    return [round(means[int(0.025 * rounds)], 4), round(means[int(0.975 * rounds) - 1], 4)]


def summarise(truth: list[str], predicted: list[str], labels: list[str]) -> dict:
    hits = [float(t == p) for t, p in zip(truth, predicted)]
    classes = per_class(truth, predicted, labels)
    decisive = [(t, p) for t, p in zip(truth, predicted) if p in ("supported", "contradicted")]
    return {"decisive_rate": round(len(decisive) / max(len(truth), 1), 4),
            "decisive_precision": round(sum(t == p for t, p in decisive) / max(len(decisive), 1), 4),
            "n": len(truth), "accuracy": round(sum(hits) / max(len(hits), 1), 4),
            "accuracy_ci95": bootstrap_mean(hits),
            "macro_f1": round(sum(c["f1"] for c in classes.values()) / len(labels), 4),
            "per_class": classes}
