"""Composition root for live checks."""
from __future__ import annotations

import httpx

from configs.settings import Settings

from ..adapters.llm_client import ChatProvider, LLMClient
from ..adapters.search import SearchClient
from ..core.engine import Rules
from .ai_service import AIService
from .pipeline import Pipeline

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
POLLINATIONS_URL = "https://gen.pollinations.ai/v1/chat/completions"


def providers_for(settings: Settings, role: str) -> list[ChatProvider]:
    """Fallback order: Groq (role model, then the other Groq model), OpenRouter, Pollinations."""
    chain = []
    if settings.groq_api_key:
        models = [settings.splitter_model, settings.llm_model]
        if role == "judge":
            models.reverse()
        # Judging is the accuracy-critical step, so its first-choice model reasons for longer.
        chain += [ChatProvider("groq", GROQ_URL, settings.groq_api_key, m, strict_schema=True,
                               reasoning_effort="medium" if role == "judge" and i == 0 else "low")
                  for i, m in enumerate(dict.fromkeys(models))]
    # Backups are used only with a model you name: "any free model" can be far too weak to judge.
    if settings.openrouter_api_key and settings.openrouter_model:
        chain.append(ChatProvider("openrouter", OPENROUTER_URL, settings.openrouter_api_key, settings.openrouter_model))
    if settings.pollinations_api_key and settings.pollinations_model:
        chain.append(ChatProvider("pollinations", POLLINATIONS_URL, settings.pollinations_api_key,
                                  settings.pollinations_model))
    return chain


def build_pipeline(settings: Settings, thresholds: dict, sources: dict, client: httpx.Client,
                   exclude_domains: tuple[str, ...] = (), end_date: str | None = None) -> Pipeline:
    ai = AIService(LLMClient(client), providers_for(settings, "split"), providers_for(settings, "judge"))
    search = SearchClient(client, settings.tavily_api_key, exclude_domains, end_date,
                          thresholds["retrieval"].get("search_depth", "basic"), settings.exa_api_key)
    return Pipeline(search, ai, Rules.from_config(thresholds), sources["strong_domains"], thresholds["retrieval"])
