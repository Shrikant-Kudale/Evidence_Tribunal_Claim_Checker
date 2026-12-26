from __future__ import annotations

from fastapi import APIRouter

from tribunal.core.engine import Rules
from tribunal.schemas.api import SandboxRequest, ScenarioInfo
from tribunal.schemas.domain import CheckResult
from tribunal.services.scenarios import SCENARIOS, run_scenario

from .._deps import thresholds
from .._errors import ApiError

router = APIRouter()


@router.get("/scenarios", response_model=list[ScenarioInfo])
def scenarios() -> list[ScenarioInfo]:
    return [ScenarioInfo(id=s.id, title=s.title, claim=s.claim, teaches=s.teaches) for s in SCENARIOS.values()]


@router.post("/sandbox", response_model=CheckResult)
def sandbox(body: SandboxRequest) -> CheckResult:
    if body.scenario not in SCENARIOS:
        raise ApiError(404, "NOT_FOUND", "No such scenario. See GET /api/v1/scenarios.")
    config = thresholds()
    return run_scenario(body.scenario, list(body.faults), Rules.from_config(config), config["retrieval"])
