"""Web search: Exa or Tavily (whichever has a key), Wikipedia as a limited keyless fallback."""
from __future__ import annotations

import html
import re
from dataclasses import dataclass

import httpx

from ..core.validation import is_web_url
from .http import ProviderError, request_json

TAVILY_URL = "https://api.tavily.com/search"
EXA_URL = "https://api.exa.ai/search"
WIKIPEDIA_URL = "https://en.wikipedia.org/w/api.php"
_TAG = re.compile(r"<[^>]+>")
# Tells Exa what the search is for, so it ranks and excerpts pages with that goal in mind.
EXA_OBJECTIVE = (
    "Check whether this is true: {query}. Rank first pages that confirm or dispute it directly, especially "
    "official, primary or established news sources reporting it in their own words. Pull the sentences that "
    "state the names, numbers, dates and places involved."
)


@dataclass(frozen=True)
class SearchHit:
    url: str
    title: str
    text: str


class SearchClient:
    def __init__(self, client: httpx.Client, tavily_key: str = "", exclude_domains: tuple[str, ...] = (),
                 end_date: str | None = None, depth: str = "basic", exa_key: str = "") -> None:
        self._client, self._key, self._depth = client, tavily_key, depth
        self._exclude, self._end_date = exclude_domains, end_date
        self._exa_key = exa_key

    def search(self, query: str, limit: int) -> tuple[list[SearchHit], str, str | None]:
        """Returns (hits, provider, warning)."""
        services = [(name, call) for name, key, call in
                    (("exa", self._exa_key, self._exa), ("tavily", self._key, self._tavily)) if key]
        problems = []
        for name, call in services:
            try:
                return call(query, limit), name, None
            except ProviderError as exc:
                problems.append(f"{name}: {exc.reason}")
        warning = (f"Web search failed ({'; '.join(problems)}); used Wikipedia only." if problems
                   else "No EXA_API_KEY or TAVILY_API_KEY, so only Wikipedia was searched.")
        return self._wikipedia(query, limit), "wikipedia", warning

    def _exa(self, query: str, limit: int) -> list[SearchHit]:
        body: dict = {"query": query[:390], "objective": EXA_OBJECTIVE.format(query=query[:390]),
                      "type": "auto", "numResults": limit, "contents": {"highlights": True}}
        if self._exclude:
            body["excludeDomains"] = list(self._exclude)
        if self._end_date:
            body["endPublishedDate"] = f"{self._end_date}T00:00:00.000Z"
        data = request_json("exa", "POST", EXA_URL, client=self._client,
                            headers={"Authorization": f"Bearer {self._exa_key}"}, json=body)
        return self._hits("exa", data, "highlights")

    @staticmethod
    def _hits(provider: str, data: dict, field: str) -> list[SearchHit]:
        results = data.get("results")
        if not isinstance(results, list):
            raise ProviderError(provider, "returned no result list")
        # Exa returns a list of excerpts; " [...] " marks the gaps, as Tavily does.
        return [SearchHit(r["url"], str(r.get("title") or ""),
                          " [...] ".join(map(str, r[field])) if isinstance(r[field], list) else str(r[field]))
                for r in results
                if isinstance(r, dict) and isinstance(r.get("url"), str) and is_web_url(r["url"]) and r.get(field)]

    def _tavily(self, query: str, limit: int) -> list[SearchHit]:
        body: dict = {"query": query[:390], "max_results": limit, "search_depth": self._depth}
        if self._exclude:
            body["exclude_domains"] = list(self._exclude)
        if self._end_date:
            body["end_date"] = self._end_date
        data = request_json("tavily", "POST", TAVILY_URL, client=self._client,
                            headers={"Authorization": f"Bearer {self._key}"}, json=body)
        return self._hits("tavily", data, "content")

    def _wikipedia(self, query: str, limit: int) -> list[SearchHit]:
        data = request_json("wikipedia", "GET", WIKIPEDIA_URL, client=self._client,
                            headers={"User-Agent": "EvidenceTribunal/1.0 (educational project)"},
                            params={"action": "query", "list": "search", "srsearch": query[:290],
                                    "srlimit": limit, "format": "json"})
        hits = []
        for item in data.get("query", {}).get("search", []):
            title = str(item.get("title", ""))
            text = html.unescape(_TAG.sub("", str(item.get("snippet", ""))))
            if title and text:
                hits.append(SearchHit("https://en.wikipedia.org/wiki/" + title.replace(" ", "_"), title, text))
        return hits
