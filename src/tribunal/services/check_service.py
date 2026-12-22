"""Cache, quota protection, the live check and best-effort persistence."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from typing import Callable

from ..observability import metrics
from ..observability.logging import get_logger
from ..schemas.domain import CheckResult, Verdict
from .pipeline import Pipeline

log = get_logger("check")
CACHE_SECONDS = 6 * 3600


class QuotaExceeded(RuntimeError):
    def __init__(self, message: str, retry_after: int) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class CheckService:
    def __init__(self, pipeline: Pipeline, kv, store, daily_limit: int, hourly_limit: int,
                 today: Callable[[], str] = lambda: datetime.now(timezone.utc).strftime("%Y-%m-%d"),
                 namespace: str = "") -> None:
        self._namespace = namespace
        self._pipeline, self._kv, self._store = pipeline, kv, store
        self._daily, self._hourly, self._today = daily_limit, hourly_limit, today

    def check(self, claim: str, client_id: str) -> CheckResult:
        key = self._namespace + "result:" + hashlib.sha256(claim.lower().encode()).hexdigest()
        cached = self._kv.get(key)
        if cached:
            metrics.increment("cache_hits_total")
            return CheckResult.model_validate_json(cached).model_copy(update={"cached": True})
        who = hashlib.sha256(client_id.encode()).hexdigest()[:16]  # raw addresses are not stored
        if self._kv.incr(f"{self._namespace}ip:{who}", 3600) > self._hourly:
            raise QuotaExceeded("Too many checks from your address this hour.", 3600)
        if self._kv.incr(f"day:{self._today()}", 86400) > self._daily:
            raise QuotaExceeded("Today's live-check budget for this demo is used up. The examples still work.", 3600)

        result = self._pipeline.run(claim)
        metrics.increment("checks_total")
        metrics.increment(f"verdict_{result.verdict.value}_total")
        for timing in result.timings:
            metrics.increment(f"stage_{timing.stage}_ms_sum", timing.ms)
        log.info("check finished", extra={"fields": {"id": result.id, "verdict": result.verdict.value,
                                                     "providers": result.providers}})
        if result.verdict is not Verdict.COULD_NOT_CHECK:  # never cache or store a failure as a result
            try:
                self._kv.set(key, result.model_dump_json(), CACHE_SECONDS)
                if self._store:
                    self._store.save(result)
            except Exception:  # persistence must not block the answer (R8)
                log.exception("could not persist result")
        return result
