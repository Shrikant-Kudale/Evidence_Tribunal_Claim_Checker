import ast
import re
from pathlib import Path

from tribunal.core.engine import Rules
from tribunal.services.scenarios import run_scenario

ROOT = Path(__file__).resolve().parents[2]


def test_core_is_pure():
    banned = {"httpx", "fastapi", "sqlite3", "requests", "os", "time", "datetime", "random", "yaml", "pathlib"}
    for path in (ROOT / "src/tribunal/core").glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Import):
                assert not {a.name.split(".")[0] for a in node.names} & banned, path
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in banned, path
                assert "adapters" not in node.module and "services" not in node.module, path


def test_rule_defaults_match_config():
    from configs.settings import get_thresholds
    assert Rules.from_config(get_thresholds()) == Rules()


def test_env_example_matches_settings():
    listed = set(re.findall(r"^([A-Z_]+)=", (ROOT / ".env.example").read_text(), re.M))
    read = set(re.findall(r'(?:env|_int)\("([A-Z_]+)"', (ROOT / "configs/settings.py").read_text()))
    assert read - {"VERCEL"} == listed - {"VITE_API_URL"}


def test_deterministic(retrieval):
    runs = [run_scenario("two-part", ["conflict"], Rules(), retrieval) for _ in range(2)]
    first, second = (r.model_dump(exclude={"id", "checked_at", "timings"}) for r in runs)
    assert first == second


def test_gitignore_does_not_drop_source_folders():
    """An unanchored "data/" once hid frontend/src/data and broke the Vercel build."""
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]
    lines = (root / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "data/" not in lines and "/data/" in lines
