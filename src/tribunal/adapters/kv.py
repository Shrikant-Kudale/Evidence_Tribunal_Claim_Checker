"""Counters and a small cache: in process memory, or Upstash Redis REST when configured."""
from __future__ import annotations

import threading
import time
from typing import Callable

import httpx

from .http import ProviderError, request_json


class MemoryKV:
    """Per-instance only. On serverless hosting each instance counts separately."""
    name = "memory"

    def __init__(self, clock: Callable[[], float] = time.time, max_items: int = 500) -> None:
        self._clock, self._max = clock, max_items
        self._data: dict[str, tuple[str, float]] = {}
        self._lock = threading.Lock()

    def _live(self, key: str) -> str | None:
        item = self._data.get(key)
        if item and item[1] > self._clock():
            return item[0]
        self._data.pop(key, None)
        return None

    def get(self, key: str) -> str | None:
        with self._lock:
            return self._live(key)

    def set(self, key: str, value: str, ttl: int) -> None:
        with self._lock:
            if len(self._data) >= self._max:
                self._data.pop(next(iter(self._data)))
            self._data[key] = (value, self._clock() + ttl)

    def incr(self, key: str, ttl: int) -> int:
        with self._lock:
            current = self._live(key)
            count = int(current or 0) + 1
            expires = self._data[key][1] if current else self._clock() + ttl
            self._data[key] = (str(count), expires)
            return count


class UpstashKV:
    """Falls back to memory if Redis is unreachable, so it never blocks a check."""
    name = "upstash"

    def __init__(self, client: httpx.Client, url: str, token: str) -> None:
        self._client, self._url, self._token = client, url, token
        self._fallback = MemoryKV()

    def _command(self, *parts: object) -> object:
        return request_json("upstash", "POST", self._url, client=self._client, attempts=1,
                            headers={"Authorization": f"Bearer {self._token}"},
                            json=[str(p) for p in parts]).get("result")

    def get(self, key: str) -> str | None:
        try:
            result = self._command("GET", key)
            return result if isinstance(result, str) else None
        except ProviderError:
            return self._fallback.get(key)

    def set(self, key: str, value: str, ttl: int) -> None:
        try:
            self._command("SET", key, value, "EX", ttl)
        except ProviderError:
            self._fallback.set(key, value, ttl)

    def incr(self, key: str, ttl: int) -> int:
        try:
            count = int(self._command("INCR", key))
            if count == 1:
                self._command("EXPIRE", key, ttl)
            return count
        except (ProviderError, TypeError, ValueError):
            return self._fallback.incr(key, ttl)
