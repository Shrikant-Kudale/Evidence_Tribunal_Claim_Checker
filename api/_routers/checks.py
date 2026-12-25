from __future__ import annotations

from fastapi import APIRouter, Depends

from configs.settings import Settings, get_settings
from tribunal.core.validation import clean_claim
from tribunal.schemas.api import CheckRequest
from tribunal.schemas.domain import CheckResult

from .._deps import check_service, client_id, thresholds
from .._errors import ApiError

router = APIRouter()


@router.post("/check", response_model=CheckResult)
def check(body: CheckRequest, settings: Settings = Depends(get_settings), service=Depends(check_service),
          who: str = Depends(client_id)) -> CheckResult:  # plain def: runs in the threadpool
    limits = thresholds()["limits"]
    claim = clean_claim(body.claim, limits["claim_min_chars"], limits["claim_max_chars"])
    if not settings.llm_ready or not settings.search_ready:
        raise ApiError(503, "NOT_CONFIGURED",
                       "Live checks need GROQ_API_KEY and EXA_API_KEY. The illustrative examples work without them.")
    return service.check(claim, who)
