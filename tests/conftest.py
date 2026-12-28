import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "src"):
    sys.path.insert(0, str(p))

from tribunal.adapters.search import SearchHit  # noqa: E402
from tribunal.schemas.domain import Cluster, Stance  # noqa: E402

RETRIEVAL = {"max_subclaims": 3, "results_per_search": 8, "passages_per_subclaim": 5,
             "passage_chars": 600, "bm25_k1": 1.5, "bm25_b": 0.75}


@pytest.fixture
def retrieval():
    return dict(RETRIEVAL)


@pytest.fixture
def cluster():
    counter = iter(range(1, 100))

    def make(stance: str, strong: bool = False) -> Cluster:
        number = next(counter)
        return Cluster(id=number, stance=Stance(stance), strong=strong, domains=[f"d{number}.example"],
                       passage_ids=[f"p{number}"])
    return make


class FakeLLM:
    """Replies are consumed in order; an Exception instance is raised."""

    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def complete(self, provider, system, user, schema_name, schema, max_tokens):
        self.calls.append((provider.name, schema_name, user))
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply if isinstance(reply, str) else json.dumps(reply)


class FakeSearch:
    def __init__(self, hits=None, error=None, warning=None):
        self.hits = hits if hits is not None else [
            SearchHit("https://a.example/1", "A", "The river bridge opened in March after long delays."),
            SearchHit("https://b.example/2", "B", "Officials confirmed March was when traffic first used the crossing.")]
        self.error, self.warning = error, warning

    def search(self, query, limit):
        if self.error:
            raise self.error
        return self.hits[:limit], "fake", self.warning
