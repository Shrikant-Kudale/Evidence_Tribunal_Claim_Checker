"""Charts for the README, drawn only from eval/results/*.json."""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RESULTS, ASSETS = ROOT / "eval" / "results", ROOT / "docs" / "assets"
FOR, MUTE, INK = "#156577", "#9aa8ae", "#132a33"


def load(name: str) -> dict:
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def style(ax, title: str) -> None:
    ax.set_title(title, loc="left", color=INK, fontsize=12, fontweight="bold")
    ax.spines[["top", "right"]].set_visible(False)
    ax.tick_params(colors=INK)


def bars(ax, names, values, highlight, errors=None) -> None:
    ax.barh(names, values, color=[FOR if n == highlight else MUTE for n in names], height=0.6, xerr=errors,
            error_kw={"ecolor": INK, "capsize": 3})
    if not ax.yaxis_inverted():  # shared axes must only be flipped once
        ax.invert_yaxis()
    ax.set_xlim(0, 1)
    for i, v in enumerate(values):
        ax.text(v + 0.035, i, f"{v:.1%}", va="center", color=INK)


def save(fig, name: str) -> None:
    ASSETS.mkdir(parents=True, exist_ok=True)
    fig.savefig(ASSETS / name, dpi=200, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    systems = load("baselines")["systems"]
    names = list(systems)
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.4), sharey=True)
    errors = [[systems[n]["accuracy"] - systems[n]["accuracy_ci95"][0] for n in names],
              [systems[n]["accuracy_ci95"][1] - systems[n]["accuracy"] for n in names]]
    bars(axes[0], names, [systems[n]["accuracy"] for n in names], "Tribunal rules", errors)
    style(axes[0], "Accuracy (synthetic cases)")
    bars(axes[1], names, [systems[n]["decisive_precision"] for n in names], "Tribunal rules")
    style(axes[1], "Right when it takes a side")
    save(fig, "baseline_ladder.png")

    ablations = load("ablations")["systems"]
    names = list(ablations)
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.2), sharey=True)
    for ax, key, title in ((axes[0], "accuracy", "Ablations: accuracy"),
                           (axes[1], "decisive_precision", "Ablations: right when it takes a side")):
        bars(ax, names, [ablations[n][key] for n in names], "Full rules")
        style(ax, title)
    save(fig, "ablations.png")

    sweeps = load("sensitivity")["sweeps"]
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.2), sharey=True)
    for ax, (key, label) in zip(axes, (("containment", "Duplicate overlap cutoff"), ("conflict_ratio", "Dispute cutoff"),
                                       ("min_independent", "Sources needed per side"))):
        x = [r["value"] for r in sweeps[key]]
        ax.plot(x, [r["accuracy"] for r in sweeps[key]], color=FOR, lw=2, marker="o", label="Accuracy")
        ax.plot(x, [r["macro_f1"] for r in sweeps[key]], color=INK, lw=2, ls="--", marker="s", label="Macro-F1")
        ax.set_xticks(x)
        ax.set_ylim(0.4, 0.75)
        style(ax, label)
    axes[0].legend(frameon=False)
    save(fig, "sensitivity.png")

    stages = load("latency")["stages"]
    fig, ax = plt.subplots(figsize=(8, 3))
    positions = range(len(stages))
    ax.barh([p - 0.2 for p in positions], [s["p50_ms"] for s in stages.values()], 0.38, color=FOR, label="p50")
    ax.barh([p + 0.2 for p in positions], [s["p95_ms"] for s in stages.values()], 0.38, color=MUTE, label="p95")
    ax.set_yticks(list(positions), list(stages))
    ax.invert_yaxis()
    ax.set_xlabel("milliseconds (local CPU; network and model time excluded)")
    ax.legend(frameon=False)
    style(ax, "Rule-stage latency")
    save(fig, "latency.png")


if __name__ == "__main__":
    main()
