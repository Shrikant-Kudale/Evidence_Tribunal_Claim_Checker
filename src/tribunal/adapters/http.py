"""One outbound POST/GET policy: timeout, bounded retry with backoff and jitter."""
from __future__ import annotations

import random
import time
from typing import Callable

import httpx

TIMEOUT_SECONDS = 15.0
_RETRYABLE = {429, 500, 502, 503, 504}
_MAX_RETRY_AFTER = 5.0


class ProviderError(RuntimeError):
    """A provider failed. The message never contains keys or response bodies."""

    def __init__(self, provider: str, reason: str) -> None:
        super().__init__(f"{provider}: {reason}")
        self.provider, self.reason = provider, reason


def request_json(provider: str, method: str, url: str, *, client: httpx.Client, attempts: int = 2,
                 sleep: Callable[[float], None] = time.sleep, **kwargs) -> dict:
    reason = "unknown error"
    for attempt in range(attempts):
        wait = 0.6 * 2**attempt + random.uniform(0, 0.4)
        try:
            response = client.request(method, url, timeout=TIMEOUT_SECONDS, **kwargs)
        except httpx.TimeoutException:
            reason = "timed out"
        except httpx.HTTPError:
            reason = "network error"
        else:
            if response.status_code < 300:
                try:
                    data = response.json()
                except ValueError as exc:
                    raise ProviderError(provider, "returned invalid JSON") from exc
                if not isinstance(data, dict):
                    raise ProviderError(provider, "returned an unexpected shape")
                return data
            reason = f"HTTP {response.status_code}"
            if response.status_code not in _RETRYABLE:
                break  # permanent: bad key, bad request, quota plan exceeded
            retry_after = response.headers.get("retry-after", "")
            if retry_after.replace(".", "", 1).isdigit():
                if float(retry_after) > _MAX_RETRY_AFTER:
                    break  # quota exhausted; waiting would only hang the request
                wait = float(retry_after)
        if attempt + 1 < attempts:
            sleep(wait)
    raise ProviderError(provider, reason)
