"""Run the live checker on real labelled claims from the deployed app."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel, ConfigDict, Field

from configs.settings import Settings, get_settings, get_sources
from tribunal.adapters.http import ProviderError
from tribunal.services import benchmark
from tribunal.services.check_service import CheckService
from tribunal.services.factory import build_pipeline

from .._deps import _kv, client_id, http_client, thresholds
from .._errors import ApiError

router = APIRouter(prefix="/eval")
PER_CLASS = 5


class EvalRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    index: int = Field(ge=0, lt=PER_CLASS * 4)


def dataset() -> list[dict]:
    try:
        return benchmark.sample(benchmark.load(http_client()), PER_CLASS)
    except ProviderError as exc:
        raise ApiError(502, "DATASET_UNAVAILABLE", f"Test claims: {exc.reason}. Try again in a minute.") from exc


@router.get("/claims")
def claims(rows: list[dict] = Depends(dataset)) -> dict:
    return {"claims": [{"index": i, "claim": r["claim"][:600], "truth": benchmark.LABEL_MAP[r["label"]]}
                       for i, r in enumerate(rows)]}


@router.post("/run")
def run(body: EvalRequest, settings: Settings = Depends(get_settings), rows: list[dict] = Depends(dataset),
        who: str = Depends(client_id)) -> dict:
    if not settings.llm_ready or not settings.search_ready:
        raise ApiError(503, "NOT_CONFIGURED", "The test needs GROQ_API_KEY and EXA_API_KEY.")
    if body.index >= len(rows):
        raise ApiError(404, "NO_SUCH_CLAIM", "There is no test claim with that number.")
    row = rows[body.index]
    pipeline = build_pipeline(settings, thresholds(), get_sources(), http_client(),
                              benchmark.leakage_domains(row, get_sources()["fact_check_domains"]),
                              benchmark.cutoff(row))
    # Only fixed dataset claims can be run here, so the per-hour limit is lifted; the daily one still applies.
    service = CheckService(pipeline, _kv(), None, settings.daily_check_limit, hourly_limit=1000,
                           namespace="eval:")
    result = service.check(row["claim"][:600], who)
    return {"index": body.index, "truth": benchmark.LABEL_MAP[row["label"]], "result": result}
