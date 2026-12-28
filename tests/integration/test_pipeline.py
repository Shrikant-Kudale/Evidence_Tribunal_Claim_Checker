import json

import httpx
import pytest

from conftest import FakeLLM, FakeSearch
from tribunal.adapters.http import ProviderError, request_json
from tribunal.adapters.kv import MemoryKV
from tribunal.adapters.llm_client import ChatProvider
from tribunal.adapters.search import SearchClient
from tribunal.core.engine import Rules
from tribunal.services.ai_service import AIService
from tribunal.services.check_service import CheckService, QuotaExceeded
from tribunal.services.pipeline import Pipeline
from tribunal.storage.database import HistoryStore

PROVIDERS = [ChatProvider("one", "u", "k", "m1"), ChatProvider("two", "u", "k", "m2")]
SPLIT = {"subclaims": [{"text": "The river bridge opened in March.", "query": "river bridge opened"}]}
LABELS = {"judgments": [{"passage_id": "s1p1", "stance": "supports", "quote": "river bridge opened in March"},
                        {"passage_id": "s1p2", "stance": "supports", "quote": "March was when traffic first used"}]}
CLAIM = "The river bridge opened in March."


def build(llm, search, retrieval):
    return Pipeline(search, AIService(llm, PROVIDERS, PROVIDERS), Rules(), [], retrieval)


def test_happy_path(retrieval):
    result = build(FakeLLM(SPLIT, LABELS), FakeSearch(), retrieval).run(CLAIM)
    assert result.verdict.value == "supported"
    assert [t.stage for t in result.timings] == ["split", "search_and_rank", "judge", "adjudicate"]


def test_invalid_json_is_retried_once_then_next_provider(retrieval):
    llm = FakeLLM(SPLIT, "nonsense", "{bad", LABELS)
    result = build(llm, FakeSearch(), retrieval).run(CLAIM)
    assert result.verdict.value == "supported" and result.providers["judge"] == "two:m2"


def test_judge_outage_is_not_reported_as_a_verdict(retrieval):
    llm = FakeLLM(SPLIT, ProviderError("one", "HTTP 429"), ProviderError("two", "timed out"))
    result = build(llm, FakeSearch(), retrieval).run(CLAIM)
    assert result.verdict.value == "could_not_check" and result.subclaims[0].error


def test_splitter_outage_uses_sentence_fallback(retrieval):
    llm = FakeLLM(ProviderError("one", "x"), ProviderError("two", "x"), LABELS)
    result = build(llm, FakeSearch(), retrieval).run(CLAIM)
    assert result.providers["split"] == "fallback" and result.verdict.value == "supported"


def test_search_outage(retrieval):
    result = build(FakeLLM(SPLIT), FakeSearch(error=ProviderError("s", "down")), retrieval).run(CLAIM)
    assert result.verdict.value == "could_not_check"


def test_degraded_search_never_reads_as_not_enough(retrieval):
    search = FakeSearch(hits=[], warning="Web search failed (timed out); used Wikipedia only.")
    assert build(FakeLLM(SPLIT), search, retrieval).run(CLAIM).verdict.value == "could_not_check"


def service(tmp_path, retrieval, llm, daily=5, hourly=5):
    store = HistoryStore(tmp_path / "t.db")
    return CheckService(build(llm, FakeSearch(), retrieval), MemoryKV(), store, daily, hourly), store


def test_cache_and_history(tmp_path, retrieval):
    svc, store = service(tmp_path, retrieval, FakeLLM(SPLIT, LABELS))
    first, second = svc.check(CLAIM, "ip"), svc.check(CLAIM, "ip")
    assert second.cached and second.id == first.id and store.page(10, 0)[0] == 1


def test_failures_are_neither_cached_nor_stored(tmp_path, retrieval):
    fail = [SPLIT, ProviderError("one", "x"), ProviderError("two", "x")]
    svc, store = service(tmp_path, retrieval, FakeLLM(*fail, SPLIT, LABELS))
    assert svc.check(CLAIM, "ip").verdict.value == "could_not_check"
    assert store.page(10, 0)[0] == 0
    assert svc.check(CLAIM, "ip").verdict.value == "supported"


def test_daily_budget(tmp_path, retrieval):
    svc, _ = service(tmp_path, retrieval, FakeLLM(SPLIT, LABELS), daily=1)
    svc.check(CLAIM, "ip")
    with pytest.raises(QuotaExceeded):
        svc.check("A completely different claim about a bridge.", "ip2")


def test_storage_failure_does_not_block_the_answer(retrieval):
    class Broken:
        def save(self, result):
            raise OSError("disk full")
    svc = CheckService(build(FakeLLM(SPLIT, LABELS), FakeSearch(), retrieval), MemoryKV(), Broken(), 5, 5)
    assert svc.check(CLAIM, "ip").verdict.value == "supported"


def _client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_retry_on_429_then_success():
    replies = [httpx.Response(429, headers={"retry-after": "1"}), httpx.Response(200, json={"ok": 1})]
    waits = []
    data = request_json("x", "POST", "https://x.test", client=_client(lambda r: replies.pop(0)), sleep=waits.append)
    assert data == {"ok": 1} and waits == [1.0]


@pytest.mark.parametrize("response, calls", [(httpx.Response(401), 1), (httpx.Response(503), 2),
                                             (httpx.Response(429, headers={"retry-after": "3600"}), 1),
                                             (httpx.Response(200, text="<html>"), 1)])
def test_permanent_and_retryable_errors(response, calls):
    seen = []

    def handler(request):
        seen.append(1)
        return response
    with pytest.raises(ProviderError):
        request_json("x", "GET", "https://x.test", client=_client(handler), sleep=lambda s: None)
    assert len(seen) == calls


def test_bad_tavily_key_falls_back_to_wikipedia_with_a_warning():
    def handler(request):
        if request.url.host == "api.tavily.com":
            return httpx.Response(401)
        return httpx.Response(200, json={"query": {"search": [{"title": "River Bridge", "snippet": "A <b>bridge</b>."}]}})
    hits, provider, warning = SearchClient(_client(handler), "bad").search("bridge", 3)
    assert provider == "wikipedia" and "failed" in warning and hits[0].text == "A bridge."


def test_tavily_request_shape_and_url_filter():
    def handler(request):
        body = json.loads(request.content)
        assert body["search_depth"] == "basic" and body["end_date"] == "2020-01-02"
        return httpx.Response(200, json={"results": [{"url": "javascript:x", "content": "bad"},
                                                     {"url": "https://ok.example", "content": "good", "title": "t"}]})
    hits, _, _ = SearchClient(_client(handler), "k", end_date="2020-01-02").search("q", 5)
    assert [h.url for h in hits] == ["https://ok.example"]


def test_exa_request_shape_and_fallback_to_tavily():
    seen = []

    def handler(request):
        seen.append((request.url.host, json.loads(request.content) if request.content else {}))
        if request.url.host == "api.exa.ai":
            return httpx.Response(401) if len(seen) > 1 else httpx.Response(200, json={"results": [
                {"url": "https://a.example/x", "title": None, "highlights": ["The bridge opened.", "In March."]},
                {"url": "javascript:alert(1)", "highlights": ["bad"]}]})
        return httpx.Response(200, json={"results": [{"url": "https://b.example/y", "content": "Bridge news."}]})

    client = SearchClient(_client(handler), "tv", ("snopes.com",), "2021-03-05", exa_key="ex")
    hits, provider, warning = client.search("bridge", 3)
    assert provider == "exa" and warning is None and [h.url for h in hits] == ["https://a.example/x"]
    assert hits[0].text == "The bridge opened. [...] In March."
    assert seen[0][1]["contents"] == {"highlights": True} and "bridge" in seen[0][1]["objective"]
    assert seen[0][1]["excludeDomains"] == ["snopes.com"] and seen[0][1]["numResults"] == 3
    assert seen[0][1]["endPublishedDate"] == "2021-03-05T00:00:00.000Z"
    hits, provider, _ = client.search("bridge", 3)
    assert provider == "tavily" and hits[0].text == "Bridge news."
