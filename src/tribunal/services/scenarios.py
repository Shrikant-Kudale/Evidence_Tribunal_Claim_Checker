"""Illustrative, entirely fictional cases for the demo and fault sandbox.

They run through the real pipeline and rules; only search results and model labels are fixed,
so they cost no quota. Nothing here describes a real event, organisation or website.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass

from ..adapters.http import ProviderError
from ..adapters.llm_client import ChatProvider
from ..adapters.search import SearchHit
from ..core.engine import Rules
from ..schemas.domain import CheckResult
from .ai_service import AIService
from .pipeline import Pipeline

STRONG = ["northwire.example", "civicdata.example", "health-board.example"]
S, R, N = "supports", "refutes", "neutral"


@dataclass(frozen=True)
class Doc:
    domain: str
    title: str
    text: str
    stance: str


@dataclass(frozen=True)
class Scenario:
    id: str
    title: str
    claim: str
    teaches: str
    parts: tuple[tuple[str, tuple[Doc, ...]], ...]


_BRIDGE = "Riverton opened the new Harbour Bridge to traffic in March after three years of construction."
_WIRE = "A viral post says the Lakeside library will close permanently next month because funding has ended."

SCENARIOS = {s.id: s for s in (
    Scenario("bridge", "Two independent sources agree", "Riverton opened its new Harbour Bridge in March.",
             "Independent agreement plus a strong source gives high confidence.", ((
        "Riverton opened its new Harbour Bridge in March.", (
            Doc("northwire.example", "Harbour Bridge opens", _BRIDGE + " The mayor led the first crossing.", S),
            Doc("riverton-gazette.example", "First cars cross", "Drivers used the Harbour Bridge for the first time on a March morning, ending long detours through the old town.", S),
            Doc("travel-notes.example", "Riverton guide", "The city has several river crossings and a popular weekend market.", N))),)),
    Scenario("vaccine", "A strong source contradicts", "The Riverton clinic stopped giving flu vaccines this winter.",
             "Two independent refutations, one from a strong source.", ((
        "The Riverton clinic stopped giving flu vaccines this winter.", (
            Doc("health-board.example", "Winter vaccination notice", "The Riverton clinic is offering flu vaccines every weekday throughout this winter season.", R),
            Doc("riverton-gazette.example", "Queues at the clinic", "Residents queued on Monday as the clinic continued its flu vaccine drive for a sixth week.", R),
            Doc("rumour-board.example", "Heard this?", "Someone told me the clinic stopped giving flu vaccines this winter, can anyone confirm?", N))),)),
    Scenario("factory", "Credible sources disagree", "The Orlo factory cut 500 jobs this year.",
             "A strong source on each side yields Disputed, not a guess.", ((
        "The Orlo factory cut 500 jobs this year.", (
            Doc("northwire.example", "Orlo job losses", "Orlo confirmed it cut 500 jobs at its factory this year, citing weaker orders.", S),
            Doc("civicdata.example", "Employment filing", "Filings show the Orlo factory reduced headcount by 120 this year, not by several hundred.", R),
            Doc("trade-weekly.example", "Orlo restructures", "Union officials say about five hundred posts have gone at the Orlo plant since January.", S))),)),
    Scenario("reprint", "Four copies, one source", "The Lakeside library will close permanently next month.",
             "Copied text is one source, however many sites repeat it.", ((
        "The Lakeside library will close permanently next month.", (
            Doc("daily-buzz.example", "Library closing", _WIRE, S),
            Doc("city-scroll.example", "Lakeside shock", _WIRE + " Share this.", S),
            Doc("newsmix.example", "Books gone", _WIRE, S),
            Doc("trendpost.example", "End of an era", "Breaking: " + _WIRE, S),
            Doc("local-lens.example", "Library hours", "The Lakeside library lists its opening hours for the coming month on its front desk.", N))),)),
    Scenario("two-part", "One claim, two parts", "Mira Sen won the Riverton election and she abolished the parking fee.",
             "A claim is only as good as its weakest part.", (
        ("Mira Sen won the Riverton election.", (
            Doc("northwire.example", "Sen wins", "Mira Sen won the Riverton mayoral election with a clear majority of votes.", S),
            Doc("riverton-gazette.example", "New mayor", "Riverton voters elected Mira Sen as mayor on Sunday, the count showed.", S))),
        ("Mira Sen abolished the Riverton parking fee.", (
            Doc("civicdata.example", "Council schedule", "The Riverton parking fee remains in force and is listed unchanged in the current schedule.", R),
            Doc("riverton-gazette.example", "Fee debate", "The council has not voted on the parking fee, which drivers continue to pay.", R))))),
)}


class _FixedSearch:
    def __init__(self, table: dict[str, list[SearchHit]], fail: bool) -> None:
        self._table, self._fail = table, fail

    def search(self, query: str, limit: int) -> tuple[list[SearchHit], str, str | None]:
        if self._fail:
            raise ProviderError("search", "timed out")
        return self._table[query][:limit], "fixture", None


class _FixedLLM:
    def __init__(self, scenario: Scenario, labels: dict[str, tuple[str, str]], bad_json: bool) -> None:
        self._scenario, self._labels, self._bad = scenario, labels, bad_json

    def complete(self, provider: ChatProvider, system: str, user: str, schema_name: str,
                 schema: dict, max_tokens: int) -> str:
        if schema_name == "split":
            return json.dumps({"subclaims": [{"text": t, "query": t} for t, _ in self._scenario.parts]})
        if self._bad:
            return "Sure! I think the answer is probably tr"
        judgments = []
        for match in re.finditer(r'<passage id="([^"]+)">(.*?)</passage>', user, re.S):
            body = match.group(2)
            for text, (stance, quote) in self._labels.items():
                if body.endswith(text):
                    judgments.append({"passage_id": match.group(1), "stance": stance, "quote": quote})
                    break
        return json.dumps({"judgments": judgments})


def _apply_faults(docs: list[Doc], faults: set[str]) -> list[Doc]:
    lead = next((d for d in docs if d.stance != N), docs[0])
    if "weak_only" in faults:
        docs = [Doc(f"blog{i}.example", d.title, d.text, d.stance) if d.domain in STRONG else d
                for i, d in enumerate(docs)]
    if "conflict" in faults:
        opposite = R if lead.stance == S else S
        word = "is not accurate" if opposite == R else "is accurate"
        docs = [Doc("health-board.example" if lead.domain != "health-board.example" else "civicdata.example",
                    "Official statement",
                    f"An official statement issued today says the earlier account {word} according to current records.",
                    opposite), *docs]
    if "reprints" in faults:
        docs = [*[Doc(f"mirror{i}.example", lead.title, lead.text, lead.stance) for i in range(1, 4)], *docs]
    return docs


def run_scenario(scenario_id: str, faults: list[str], rules: Rules, retrieval: dict) -> CheckResult:
    scenario = SCENARIOS[scenario_id]
    chosen = set(faults)
    table: dict[str, list[SearchHit]] = {}
    labels: dict[str, tuple[str, str]] = {}
    for statement, docs in scenario.parts:
        docs = _apply_faults(list(docs), chosen)
        table[statement] = [SearchHit(f"https://{d.domain}/{scenario.id}", d.title, d.text) for d in docs]
        for d in docs:
            quote = "" if d.stance == N else " ".join(d.text.split()[:14])
            if "fake_quote" in chosen and d.stance != N and d.domain in STRONG:
                quote = "this sentence was never written anywhere in the source"
            labels[d.text] = (d.stance, quote)
    provider = [ChatProvider("fixture", "", "", "fixed-labels")]
    ai = AIService(_FixedLLM(scenario, labels, "bad_json" in chosen), provider, provider)
    # The demo keeps every passage so injected faults are visible.
    cfg = {**retrieval, "passages_per_subclaim": 12, "results_per_search": 12}
    result = Pipeline(_FixedSearch(table, "search_timeout" in chosen), ai, rules, STRONG, cfg).run(scenario.claim)
    return result.model_copy(update={"illustrative": True})
