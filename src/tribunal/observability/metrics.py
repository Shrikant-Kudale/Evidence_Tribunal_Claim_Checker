"""In-process counters exposed in Prometheus text format (per instance)."""
from __future__ import annotations

import threading
from collections import Counter

_counts: Counter[str] = Counter()
_lock = threading.Lock()


def increment(name: str, amount: float = 1) -> None:
    with _lock:
        _counts[name] += amount


def render() -> str:
    with _lock:
        return "".join(f"tribunal_{name} {value}\n" for name, value in sorted(_counts.items()))
