"""Offline evaluation of the decision rules on synthetic cases. No network, no keys.

    python -m eval.run_offline
"""
from __future__ import annotations

import json
import platform
from dataclasses import replace
from datetime import date

from . import _paths  # noqa: F401
from .baselines import ABLATIONS, FULL, LADDER, by_rules
from .ceiling import ceiling
from . import simulator
from .metrics import bootstrap_mean, summarise
from .simulator import ASSUMPTIONS, LABELS, make_case

SEEDS = [201, 202, 203, 204, 205]  # test seeds; not used to choose any rule or cutoff
PER_SEED = 400
RESULTS = _paths.ROOT / "eval" / "results"
NAMES = [v.value for v in LABELS]


def write(name: str, payload: dict) -> None:
    RESULTS.mkdir(parents=True, exist_ok=True)
    temp = RESULTS / f"{name}.tmp"
    temp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    temp.replace(RESULTS / f"{name}.json")


def main() -> None:
    cases = [make_case(seed, i) for seed in SEEDS for i in range(PER_SEED)]
    truth = [c.truth.value for c in cases]
    meta = {"data": "synthetic (eval/simulator.py)", "measures": "decision rules only, not real-world accuracy",
            "cases": len(cases), "seeds": SEEDS, "assumptions": ASSUMPTIONS,
            "python": platform.python_version(), "date": date.today().isoformat()}

    def score(decide):
        predicted = [decide(c).value for c in cases]
        out = summarise(truth, predicted, NAMES)
        out["accuracy_by_seed"] = [round(sum(t == p for t, p in zip(truth[i:i + PER_SEED], predicted[i:i + PER_SEED])) / PER_SEED, 4)
                                   for i in range(0, len(cases), PER_SEED)]
        return out, [float(t == p) for t, p in zip(truth, predicted)]

    ladder = {name: score(fn) for name, fn in LADDER.items()}
    full_hits = ladder["Tribunal rules"][1]
    write("baselines", {"meta": meta, "systems": {n: r[0] for n, r in ladder.items()},
                        "paired_gain_over_page_vote": {
                            "mean": round(sum(a - b for a, b in zip(full_hits, ladder["Page vote"][1])) / len(cases), 4),
                            "ci95": bootstrap_mean([a - b for a, b in zip(full_hits, ladder["Page vote"][1])])}})

    ablations = {}
    for name, fn in ABLATIONS.items():
        summary, hits = score(fn)
        delta = [h - f for h, f in zip(hits, full_hits)]
        summary["delta_vs_full"] = {"mean": round(sum(delta) / len(delta), 4), "ci95": bootstrap_mean(delta)}
        ablations[name] = summary
    write("ablations", {"meta": meta, "systems": ablations})

    write("ceiling", {"meta": meta, "systems": {"Best possible from source counts": ceiling(cases)}})

    # Do the gains survive when the simulator's assumptions change? None of these were used for tuning.
    shifts = {"Noisier judge": {"judge_error_rate": 0.15}, "Less reliable sources": {"strong_origin_accuracy": 0.8, "weak_origin_accuracy": 0.65},
              "More silent sources": {"origin_silent_rate": 0.4}, "Heavier copying": {"reprint_probability": 0.7},
              "Heavier editing": {"max_edited_words_per_reprint": 12}}
    robustness = {}
    original = dict(simulator.ASSUMPTIONS)
    for label, change in shifts.items():
        simulator.ASSUMPTIONS.update(change)
        try:
            shifted = [make_case(seed, i) for seed in SEEDS for i in range(PER_SEED)]
            answers = [c.truth.value for c in shifted]
            robustness[label] = {n: summarise(answers, [fn(c).value for c in shifted], NAMES)
                                 for n, fn in LADDER.items() if n != "Majority class"}
        finally:
            simulator.ASSUMPTIONS.clear()
            simulator.ASSUMPTIONS.update(original)
    write("robustness", {"meta": meta, "shifts": robustness})
    for label, row in robustness.items():
        print(label, {n: (s["accuracy"], s["decisive_precision"]) for n, s in row.items()})

    sweep = {"containment": [], "conflict_ratio": [], "min_independent": []}
    for value in (0.3, 0.4, 0.5, 0.7, 1.0):
        s = score(by_rules(replace(FULL, conflict_ratio=value)))[0]
        sweep["conflict_ratio"].append({"value": value, "accuracy": s["accuracy"], "macro_f1": s["macro_f1"]})
    for value in (0.2, 0.4, 0.6, 0.8, 1.0):
        s = score(by_rules(replace(FULL, containment=value)))[0]
        sweep["containment"].append({"value": value, "accuracy": s["accuracy"], "macro_f1": s["macro_f1"]})
    for value in (1, 2, 3):
        s = score(by_rules(replace(FULL, min_independent=value)))[0]
        sweep["min_independent"].append({"value": value, "accuracy": s["accuracy"], "macro_f1": s["macro_f1"]})
    write("sensitivity", {"meta": meta, "sweeps": sweep})

    for name, (summary, _) in ladder.items():
        print(f"{name:16s} decisive={summary['decisive_rate']:.3f}@{summary['decisive_precision']:.3f} accuracy={summary['accuracy']:.3f} macro_f1={summary['macro_f1']:.3f} ci={summary['accuracy_ci95']}")
    for name, summary in ablations.items():
        print(f"{name:30s} decisive={summary['decisive_rate']:.3f}@{summary['decisive_precision']:.3f} accuracy={summary['accuracy']:.3f} delta={summary['delta_vs_full']}")
    print(sweep)


if __name__ == "__main__":
    main()
