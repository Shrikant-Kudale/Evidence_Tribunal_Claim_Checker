"""FastAPI app. Local: uvicorn api.main:app. Vercel: the single function for /api/*."""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
for _path in (_ROOT, _ROOT / "src"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402

from api import _errors  # noqa: E402
from api._routers import checks, data, evaluate, health, sandbox  # noqa: E402
from configs.settings import get_settings  # noqa: E402

MAX_BODY_BYTES = 8_000


def create_app() -> FastAPI:
    app = FastAPI(title="Evidence Tribunal", version="4.0.0", docs_url="/api/docs",
                  openapi_url="/api/openapi.json", redoc_url=None)
    origins = get_settings().allowed_origins
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=list(origins), allow_methods=["GET", "POST"],
                           allow_headers=["Content-Type"])

    @app.middleware("http")
    async def guard(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex[:12]
        length = request.headers.get("content-length", "0")
        if request.method == "POST" and (not length.isdigit() or int(length) > MAX_BODY_BYTES):
            return _errors.envelope(request, 413, "TOO_LARGE", "Request body is too large.")
        try:
            response = await call_next(request)
        except Exception:
            _errors.log.exception("unhandled error", extra={"fields": {"request_id": request.state.request_id}})
            return _errors.envelope(request, 500, "INTERNAL", "Something went wrong on the server.")
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    _errors.register(app)
    for module in (checks, sandbox, data, evaluate, health):
        app.include_router(module.router, prefix="/api/v1")
    return app


app = create_app()
