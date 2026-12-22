"""Request and response models for the HTTP layer."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from .domain import CheckResult

Fault = Literal["reprints", "conflict", "weak_only", "fake_quote", "bad_json", "search_timeout"]


class CheckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim: str = Field(max_length=2000)


class SandboxRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario: str = Field(max_length=60)
    faults: list[Fault] = Field(default_factory=list, max_length=6)


class ScenarioInfo(BaseModel):
    id: str
    title: str
    claim: str
    teaches: str


class HistoryPage(BaseModel):
    total: int
    records: list[CheckResult]
