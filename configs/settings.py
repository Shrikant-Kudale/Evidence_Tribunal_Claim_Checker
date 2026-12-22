"""The only module that reads environment variables (playbook R6)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _load_dotenv(path: Path) -> None:
    """Minimal .env loader for local runs; real environment variables win."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def _int(name: str, default: int) -> int:
    raw = os.environ.get(name, "").strip()
    if not raw:
        return default
    try:
        value = int(raw)
    except ValueError as exc:
        raise RuntimeError(f"Environment variable {name} must be an integer, got {raw!r}") from exc
    if value < 0:
        raise RuntimeError(f"Environment variable {name} must not be negative")
    return value


@dataclass(frozen=True)
class Settings:
    groq_api_key: str = field(default="", repr=False)
    tavily_api_key: str = field(default="", repr=False)
    exa_api_key: str = field(default="", repr=False)
    openrouter_api_key: str = field(default="", repr=False)
    pollinations_api_key: str = field(default="", repr=False)
    llm_model: str = "openai/gpt-oss-120b"
    splitter_model: str = "openai/gpt-oss-20b"
    openrouter_model: str = ""
    pollinations_model: str = ""
    daily_check_limit: int = 25
    ip_checks_per_hour: int = 6
    upstash_url: str = ""
    upstash_token: str = field(default="", repr=False)
    allowed_origins: tuple[str, ...] = ()
    database_path: str = "data/tribunal.db"
    on_vercel: bool = False

    @property
    def search_ready(self) -> bool:
        return bool(self.exa_api_key or self.tavily_api_key)

    @property
    def llm_ready(self) -> bool:
        return bool(self.groq_api_key or (self.openrouter_api_key and self.openrouter_model)
                    or (self.pollinations_api_key and self.pollinations_model))


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    _load_dotenv(ROOT / ".env")
    env = os.environ.get
    return Settings(
        groq_api_key=env("GROQ_API_KEY", "").strip(),
        tavily_api_key=env("TAVILY_API_KEY", "").strip(),
        exa_api_key=env("EXA_API_KEY", "").strip(),
        openrouter_api_key=env("OPENROUTER_API_KEY", "").strip(),
        pollinations_api_key=env("POLLINATIONS_API_KEY", "").strip(),
        llm_model=env("LLM_MODEL", "").strip() or "openai/gpt-oss-120b",
        splitter_model=env("SPLITTER_MODEL", "").strip() or "openai/gpt-oss-20b",
        openrouter_model=env("OPENROUTER_MODEL", "").strip(),
        pollinations_model=env("POLLINATIONS_MODEL", "").strip(),
        daily_check_limit=_int("DAILY_CHECK_LIMIT", 25),
        ip_checks_per_hour=_int("IP_CHECKS_PER_HOUR", 6),
        upstash_url=env("UPSTASH_REDIS_REST_URL", "").strip().rstrip("/"),
        upstash_token=env("UPSTASH_REDIS_REST_TOKEN", "").strip(),
        allowed_origins=tuple(o.strip() for o in env("ALLOWED_ORIGINS", "").split(",") if o.strip() and o.strip() != "*"),
        database_path=env("DATABASE_PATH", "").strip() or "data/tribunal.db",
        on_vercel=bool(env("VERCEL")),
    )


@lru_cache(maxsize=1)
def get_thresholds() -> dict:
    return yaml.safe_load((ROOT / "configs" / "thresholds.yaml").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def get_sources() -> dict:
    return yaml.safe_load((ROOT / "configs" / "sources.yaml").read_text(encoding="utf-8"))
