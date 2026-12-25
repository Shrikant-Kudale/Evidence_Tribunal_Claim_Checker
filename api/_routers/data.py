from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, Response

from configs.settings import ROOT
from tribunal.schemas.api import HistoryPage
from tribunal.security.sanitize import csv_safe

from .._deps import history_store
from .._errors import ApiError

router = APIRouter()


def _require(store):
    if store is None:
        raise ApiError(404, "NO_SERVER_HISTORY", "This deployment keeps history in your browser only.")
    return store


@router.get("/history", response_model=HistoryPage)
def history(limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0),
            store=Depends(history_store)) -> HistoryPage:
    total, records = _require(store).page(limit, offset)
    return HistoryPage(total=total, records=records)


@router.get("/export")
def export(store=Depends(history_store)) -> Response:
    _, records = _require(store).page(1000, 0)
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["id", "checked_at", "verdict", "confidence", "claim"])
    for r in records:
        writer.writerow([csv_safe(v) for v in (r.id, r.checked_at, r.verdict.value, r.confidence.value, r.claim)])
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return Response(out.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="checks-{stamp}.csv"'})


@router.get("/benchmarks")
def benchmarks() -> dict:
    results = ROOT / "eval" / "results"
    return {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(results.glob("*.json"))}
