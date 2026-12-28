import pytest
from fastapi.testclient import TestClient

from api.main import app
from configs.settings import Settings, get_settings


@pytest.fixture
def client(tmp_path):
    settings = Settings(database_path=str(tmp_path / "api.db"))
    app.dependency_overrides[get_settings] = lambda: settings
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_and_ready_without_keys(client):
    assert client.get("/api/v1/health").json()["live_checks"] is False
    assert client.get("/api/v1/ready").status_code == 503


def test_live_check_without_keys_is_explained(client):
    response = client.post("/api/v1/check", json={"claim": "The river bridge opened in March."})
    assert response.status_code == 503 and response.json()["error"]["code"] == "NOT_CONFIGURED"


@pytest.mark.parametrize("body, status", [({}, 422), ({"claim": "short"}, 422), ({"claim": 5}, 422),
                                          ({"claim": "a b c d e f g h", "role": "admin"}, 422),
                                          ({"claim": "x" * 9000}, 413)])
def test_bad_input(client, body, status):
    response = client.post("/api/v1/check", json=body)
    assert response.status_code == status and "Traceback" not in response.text


def test_every_scenario_runs(client):
    expected = {"bridge": "supported", "vaccine": "contradicted", "factory": "disputed",
                "reprint": "not_enough_evidence", "two-part": "contradicted"}
    listed = [s["id"] for s in client.get("/api/v1/scenarios").json()]
    assert listed == list(expected)
    for name, verdict in expected.items():
        body = client.post("/api/v1/sandbox", json={"scenario": name}).json()
        assert body["verdict"] == verdict and body["illustrative"] is True


@pytest.mark.parametrize("fault, verdict", [("reprints", "supported"), ("conflict", "disputed"),
                                            ("fake_quote", "not_enough_evidence"), ("bad_json", "could_not_check"),
                                            ("search_timeout", "could_not_check")])
def test_faults_fail_closed(client, fault, verdict):
    assert client.post("/api/v1/sandbox", json={"scenario": "bridge", "faults": [fault]}).json()["verdict"] == verdict


def test_unknown_scenario_and_fault(client):
    assert client.post("/api/v1/sandbox", json={"scenario": "nope"}).status_code == 404
    assert client.post("/api/v1/sandbox", json={"scenario": "bridge", "faults": ["rm"]}).status_code == 422


def test_history_export_config_metrics(client):
    assert client.get("/api/v1/history").json() == {"total": 0, "records": []}
    assert client.get("/api/v1/history?limit=500").status_code == 422
    assert client.get("/api/v1/export").text.startswith("id,checked_at")
    assert client.get("/api/v1/config").json()["thresholds"]["verdict"]["min_independent"] == 2
    assert client.get("/api/v1/metrics").status_code == 200
    assert "baselines" in client.get("/api/v1/benchmarks").json()


def test_no_server_history_on_vercel(client):
    app.dependency_overrides[get_settings] = lambda: Settings(on_vercel=True)
    assert client.get("/api/v1/history").status_code == 404
    assert client.get("/api/v1/health").json()["history"] == "browser"
