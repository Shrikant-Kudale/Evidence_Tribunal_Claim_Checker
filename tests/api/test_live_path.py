"""The live endpoints end to end, with the outside services replaced by stand-ins."""
import pytest
from fastapi.testclient import TestClient

from api import _deps
from api._routers import evaluate
from api.main import app
from configs.settings import Settings, get_settings
from tests.fake_services import client as fake_client


@pytest.fixture(params=["exa_api_key", "tavily_api_key"])
def search_key(request):
    return request.param


@pytest.fixture
def client(monkeypatch, tmp_path, search_key):
    fake = fake_client()
    for module in (_deps, evaluate):
        monkeypatch.setattr(module, "http_client", lambda: fake)
    _deps._kv.cache_clear()
    settings = Settings(groq_api_key="test", **{search_key: "test"}, ip_checks_per_hour=1,
                        database_path=str(tmp_path / "live.db"))
    app.dependency_overrides[get_settings] = lambda: settings
    yield TestClient(app)
    app.dependency_overrides.clear()
    _deps._kv.cache_clear()


def test_live_check(client, search_key):
    body = client.post("/api/v1/check", json={"claim": "Invented town Elm opened a new library."}).json()
    assert body["verdict"] == "supported" and body["providers"]["search"] == search_key.split("_")[0]
    assert body["providers"]["judge"] == "groq:openai/gpt-oss-120b"


def test_accuracy_test_runs_every_claim_despite_the_hourly_limit(client):
    claims = client.get("/api/v1/eval/claims").json()["claims"]
    assert [c["truth"] for c in claims] == ["supported", "contradicted", "disputed", "not_enough_evidence"]
    for claim in claims:
        response = client.post("/api/v1/eval/run", json={"index": claim["index"]})
        assert response.status_code == 200 and response.json()["result"]["verdict"] == "supported"
    assert client.post("/api/v1/eval/run", json={"index": 19}).status_code == 404
    assert client.post("/api/v1/eval/run", json={"index": 0, "claim": "my own"}).status_code == 422
