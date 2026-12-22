"""Typed shapes shared by core, services, API and tests (defined once, R5)."""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class Stance(str, Enum):
    SUPPORTS = "supports"
    REFUTES = "refutes"
    NEUTRAL = "neutral"


class Verdict(str, Enum):
    SUPPORTED = "supported"
    CONTRADICTED = "contradicted"
    DISPUTED = "disputed"
    NOT_ENOUGH = "not_enough_evidence"
    COULD_NOT_CHECK = "could_not_check"


class Confidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class Passage(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(min_length=1, max_length=40)
    url: str = Field(max_length=2000)
    title: str = Field(default="", max_length=300)
    text: str = Field(max_length=4000)


class Judgment(BaseModel):
    passage_id: str
    stance: Stance
    quote: str = ""


class Evidence(BaseModel):
    """A passage after validation: what the judge said and whether the quote held up."""
    passage: Passage
    domain: str
    strong: bool
    stance: Stance
    quote: str = ""
    quote_rejected: bool = False
    cluster: int = 0


class Cluster(BaseModel):
    id: int
    stance: Stance
    mixed: bool = False
    strong: bool
    domains: list[str]
    passage_ids: list[str]


class Flip(BaseModel):
    """Counterfactual: what the verdict becomes if one source cluster is removed."""
    cluster: int
    verdict: Verdict


class Ruling(BaseModel):
    verdict: Verdict
    confidence: Confidence
    rule: str
    reason: str
    support_clusters: int = 0
    refute_clusters: int = 0


class SubClaimResult(BaseModel):
    text: str
    query: str
    ruling: Ruling
    evidence: list[Evidence] = []
    clusters: list[Cluster] = []
    flips: list[Flip] = []
    error: str | None = None


class StageTiming(BaseModel):
    stage: str
    ms: float


class CheckResult(BaseModel):
    id: str
    claim: str
    checked_at: str
    verdict: Verdict
    confidence: Confidence
    reason: str
    subclaims: list[SubClaimResult]
    timings: list[StageTiming] = []
    providers: dict[str, str] = {}
    notes: list[str] = []
    illustrative: bool = False
    cached: bool = False
