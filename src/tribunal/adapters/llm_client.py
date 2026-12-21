"""OpenAI-compatible chat providers behind one interface."""
from __future__ import annotations

from dataclasses import dataclass

import httpx

from .http import ProviderError, request_json


@dataclass(frozen=True)
class ChatProvider:
    name: str
    url: str
    api_key: str
    model: str
    strict_schema: bool = False
    reasoning_effort: str = "low"


class LLMClient:
    def __init__(self, client: httpx.Client) -> None:
        self._client = client

    def complete(self, provider: ChatProvider, system: str, user: str, schema_name: str,
                 schema: dict, max_tokens: int) -> str:
        body: dict = {
            "model": provider.model,
            "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
            "max_tokens": max_tokens,
        }
        if provider.strict_schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {
                "name": schema_name, "strict": True, "schema": schema}}
        if "gpt-oss" in provider.model and provider.name == "groq":
            body["reasoning_effort"] = provider.reasoning_effort
            body["max_completion_tokens"] = body.pop("max_tokens")
        data = request_json(provider.name, "POST", provider.url, client=self._client,
                            headers={"Authorization": f"Bearer {provider.api_key}"}, json=body)
        try:
            content = data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(provider.name, "reply had no message") from exc
        if not isinstance(content, str) or not content.strip():
            raise ProviderError(provider.name, "reply was empty")
        return content
