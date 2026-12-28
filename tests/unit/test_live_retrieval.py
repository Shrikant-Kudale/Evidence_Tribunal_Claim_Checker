"""What the judge gets to read, and which quotes and test claims are accepted."""
import httpx
import pytest

from configs.settings import Settings, get_thresholds
from tribunal.adapters.http import ProviderError
from tribunal.adapters.search import SearchHit
from tribunal.core.engine import Rules
from tribunal.core.text import best_excerpt
from tribunal.core.validation import quote_in_passage
from tribunal.services import benchmark
from tribunal.services.factory import providers_for
from tribunal.services.pipeline import Pipeline

PAGE = "Subscribe to our newsletter today. " * 30 + "The Harbour Bridge opened to traffic in March."


def test_excerpt_keeps_the_relevant_sentence_from_deep_in_a_page():
    excerpt = best_excerpt("Harbour Bridge opened in March", PAGE, 200)
    assert "Harbour Bridge opened" in excerpt and len(excerpt) <= 200


@pytest.mark.parametrize("quote,expected", [
    ("the council, said on Tuesday", True),
    ("The council said ... will close in May", True),
    ("will close in May ... The council said", False),
    ("the council said it will not close", False),
    ("council ... close", False),
])
def test_quote_check_ignores_punctuation_but_not_words(quote, expected):
    passage = "The council said on Tuesday: the library will close in May."
    assert quote_in_passage(quote, passage) is expected


class Recorder:
    def __init__(self, hits):
        self.hits, self.queries = hits, []

    def search(self, query, limit):
        self.queries.append(query)
        return self.hits, "tavily", None


def test_second_search_and_one_passage_per_site_first():
    hits = [SearchHit(f"https://a.example/{i}", "t", f"Bridge opened report number {i} alpha{i} beta{i}") for i in range(6)]
    hits.append(SearchHit("https://b.example/x", "t", "Completely separate wording about traffic on the bridge"))
    cfg = {"results_per_search": 8, "passages_per_subclaim": 2, "passage_chars": 900, "bm25_k1": 1.5,
           "bm25_b": 0.75, "second_search": True, "max_subclaims": 3, "judge_char_budget": 13000}

    class Splitter:
        def split(self, claim, limit):
            return [("The bridge opened in March.", "bridge opened")], "fake", None

        def judge(self, batches):
            return [], "fake"

    search = Recorder(hits)
    result = Pipeline(search, Splitter(), Rules(), [], cfg).run("The bridge opened in March.")
    assert search.queries == ["bridge opened", "The bridge opened in March. fact check"]
    assert {e.domain for e in result.subclaims[0].evidence} == {"a.example", "b.example"}


def test_passage_budget_fits_the_token_limit():
    cfg = get_thresholds()["retrieval"]
    most = cfg["max_subclaims"] * cfg["passages_per_subclaim"]
    per_passage = min(cfg["passage_chars"], cfg["judge_char_budget"] // most)
    assert most * per_passage <= cfg["judge_char_budget"]


def test_backup_providers_need_a_named_model():
    assert providers_for(Settings(openrouter_api_key="k"), "judge") == []
    assert not Settings(openrouter_api_key="k").llm_ready
    chain = providers_for(Settings(groq_api_key="g", openrouter_api_key="k", openrouter_model="m/x"), "judge")
    assert [p.reasoning_effort for p in chain] == ["medium", "low", "low"]
    assert chain[0].model == "openai/gpt-oss-120b"


ROWS = [{"claim": f"Claim number {i} here", "label": label, "claim_date": "5-3-2021",
         "fact_checking_article": "https://www.checker.example/a", "original_claim_url": None}
        for i, label in enumerate(list(benchmark.LABEL_MAP) * 3)]


def test_sample_is_balanced_and_blocks_the_answer():
    chosen = benchmark.sample(benchmark.parse(ROWS), 2)
    assert [r["label"] for r in chosen[:4]] == list(benchmark.LABEL_MAP)
    assert len(chosen) == 8
    assert benchmark.leakage_domains(chosen[0], ["snopes.com"]) == ("snopes.com", "checker.example")
    assert benchmark.cutoff(chosen[0]) == "2021-03-05"


def test_dataset_download_failure_is_reported():
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    with pytest.raises(ProviderError):
        benchmark.load(client)
