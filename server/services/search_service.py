"""Service for web search using Tavily API to augment diagnosis."""

from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class SearchService:
    """Tavily search client for fetching external troubleshooting context."""

    def __init__(self, api_key: str, enabled: bool = True):
        self._api_key = api_key.strip()
        self._enabled = enabled and bool(self._api_key)
        self._base_url = "https://api.tavily.com/search"

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def search(self, query: str, max_results: int = 5) -> list[dict[str, Any]]:
        """Perform a web search and return a list of relevant results."""
        if not self._enabled:
            return []

        if not query.strip():
            return []

        payload = {
            "api_key": self._api_key,
            "query": query,
            "search_depth": "smart",
            "max_results": max_results,
            "include_answer": True,
            "include_raw_content": False,
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(self._base_url, json=payload)
                resp.raise_for_status()
                data = resp.json()
                return data.get("results", [])
        except Exception:
            logger.exception("Tavily search failed for query: %s", query)
            return []

    async def get_search_context(self, query: str, max_results: int = 3) -> str:
        """Fetch search results and format them as a context string for LLM."""
        results = await self.search(query, max_results=max_results)
        if not results:
            return ""

        context_parts = ["--- Web Search Context ---"]
        for i, res in enumerate(results, 1):
            title = res.get("title", "No Title")
            content = res.get("content", "")
            url = res.get("url", "")
            context_parts.append(f"{i}. {title}\nContent: {content}\nSource: {url}")
        
        return "\n\n".join(context_parts)
