import re
from pathlib import Path

from fastapi.testclient import TestClient

from api import _deps
from api.main import app
from configs.settings import Settings, get_settings

ROOT = Path(__file__).resolve().parents[2]


def test_keys_never_appear_in_responses_or_repr():
    secret = "gsk_test_not_a_real_key"
    settings = Settings(groq_api_key=secret, tavily_api_key=secret)
    assert secret not in repr(settings)
    app.dependency_overrides[get_settings] = lambda: settings
    try:
        client = TestClient(app)
        for path in ("/api/v1/health", "/api/v1/ready", "/api/v1/config", "/api/v1/metrics"):
            assert secret not in client.get(path).text
    finally:
        app.dependency_overrides.clear()


def test_unhandled_errors_hide_the_traceback():
    def boom():
        raise RuntimeError("internal detail")
    app.dependency_overrides[_deps.history_store] = boom
    try:
        response = TestClient(app, raise_server_exceptions=False).get("/api/v1/history")
        assert response.status_code == 500 and "internal detail" not in response.text
    finally:
        app.dependency_overrides.clear()


def test_no_secrets_committed():
    pattern = re.compile(r"(gsk_[A-Za-z0-9]{20,}|tvly-[A-Za-z0-9]{20,}|sk-or-v1-[a-f0-9]{20,})")
    for path in ROOT.rglob("*"):
        if path.is_file() and path.suffix in {".py", ".ts", ".tsx", ".json", ".yaml", ".md", ".example"} \
                and "node_modules" not in path.parts:
            assert not pattern.search(path.read_text(encoding="utf-8", errors="ignore")), path
