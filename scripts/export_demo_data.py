"""Records the illustrative scenarios and benchmark files for the web app's offline fallback.

    python scripts/export_demo_data.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src")]

from configs.settings import get_sources, get_thresholds  # noqa: E402
from tribunal.core.engine import Rules  # noqa: E402
from tribunal.services.scenarios import SCENARIOS, run_scenario  # noqa: E402

FAULTS = ["", "reprints", "conflict", "weak_only", "fake_quote", "bad_json", "search_timeout"]


def main() -> None:
    config = get_thresholds()
    rules = Rules.from_config(config)
    runs = {}
    for scenario in SCENARIOS:
        for fault in FAULTS:
            result = run_scenario(scenario, [fault] if fault else [], rules, config["retrieval"])
            runs[f"{scenario}|{fault}"] = result.model_dump(mode="json") | {"id": f"rec-{scenario}-{fault or 'none'}",
                                                                           "checked_at": "", "timings": []}
    payload = {
        "scenarios": [{"id": s.id, "title": s.title, "claim": s.claim, "teaches": s.teaches} for s in SCENARIOS.values()],
        "runs": runs,
        "config": {"thresholds": config, "strong_domains": get_sources()["strong_domains"]},
        "benchmarks": {p.stem: json.loads(p.read_text(encoding="utf-8"))
                       for p in sorted((ROOT / "eval" / "results").glob("*.json"))},
    }
    target = ROOT / "frontend" / "src" / "data" / "recorded.json"
    target.write_text(json.dumps(payload, separators=(",", ":")) + "\n", encoding="utf-8")
    print(f"wrote {target.relative_to(ROOT)} ({target.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
