"""Shared instances, wired once and overridable in tests."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import httpx
from fastapi import Depends, Request

from configs.settings import ROOT, Settings, get_settings, get_sources, get_thresholds
from tribunal.adapters.kv import MemoryKV, UpstashKV
from tribunal.core.validation import validate_thresholds
from tribunal.observability.logging import get_logger
from tribunal.services.check_service import CheckService
from tribunal.services.factory import build_pipeline
from tribunal.storage.database import HistoryStore


@lru_cache(maxsize=1)
def http_client() -> httpx.Client:
    return httpx.Client()


def thresholds() -> dict:
    return validate_thresholds(get_thresholds())


@lru_cache(maxsize=1)
def _kv():
    settings = get_settings()
    if settings.upstash_url and settings.upstash_token:
        return UpstashKV(http_client(), settings.upstash_url, settings.upstash_token)
    return MemoryKV()


@lru_cache(maxsize=1)
def _store(path: str) -> HistoryStore | None:
    try:
        target = Path(path)
        return HistoryStore(target if target.is_absolute() else ROOT / target)
    except Exception:
        get_logger("storage").exception("history disabled")
        return None


def history_store(settings: Settings = Depends(get_settings)) -> HistoryStore | None:
    return None if settings.on_vercel else _store(settings.database_path)


def check_service(settings: Settings = Depends(get_settings), store=Depends(history_store)) -> CheckService:
    pipeline = build_pipeline(settings, thresholds(), get_sources(), http_client())
    return CheckService(pipeline, _kv(), store, settings.daily_check_limit, settings.ip_checks_per_hour)


def client_id(request: Request, settings: Settings = Depends(get_settings)) -> str:
    # Only trust the forwarding header behind Vercel, which sets it itself.
    forwarded = request.headers.get("x-forwarded-for", "") if settings.on_vercel else ""
    return forwarded.split(",")[0].strip() or (request.client.host if request.client else "unknown")
