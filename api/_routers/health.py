from __future__ import annotations

from fastapi import APIRouter, Depends, Response
from fastapi.responses import JSONResponse

from configs.settings import Settings, get_settings, get_sources
from tribunal.observability import metrics

from .._deps import history_store, thresholds

router = APIRouter()


@router.get("/health")
def health(settings: Settings = Depends(get_settings), store=Depends(history_store)) -> dict:
    return {"status": "ok",
            "runtime": "vercel" if settings.on_vercel else "local",
            "version": "4.0.0",
            "language_model_key": settings.llm_ready,
            "search_key": settings.search_ready,
            "live_checks": settings.llm_ready and settings.search_ready,
            "history": "sqlite" if store else "browser"}


@router.get("/ready")
def ready(settings: Settings = Depends(get_settings)) -> JSONResponse:
    """Reports what is configured. It does not call providers, which would spend quota."""
    checks = {"language_model_key": settings.llm_ready, "search_key": settings.search_ready}
    ok = all(checks.values())
    return JSONResponse({"ready": ok, "checks": checks}, status_code=200 if ok else 503)


@router.get("/config")
def config() -> dict:
    return {"thresholds": thresholds(), "strong_domains": get_sources()["strong_domains"]}


@router.get("/metrics")
def prometheus() -> Response:
    return Response(metrics.render(), media_type="text/plain; version=0.0.4")
