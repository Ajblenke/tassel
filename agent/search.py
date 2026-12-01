"""Web search backends for the researcher (decision D22).

A backend is any function `(query, max_results) -> list[SearchResult]`.
The researcher's `web_search` tool calls it, so a backend can be swapped
(DuckDuckGo now, perhaps Firecrawl later) without touching the agent.
"""

from collections.abc import Callable
from typing import TypedDict


class SearchResult(TypedDict):
    """One web search hit, as every backend returns it."""

    title: str
    url: str
    snippet: str


SearchFn = Callable[[str, int], list[SearchResult]]


def duckduckgo_search(query: str, max_results: int) -> list[SearchResult]:
    """Search DuckDuckGo with the `ddgs` package. No API key.

    Raises `ddgs.exceptions.DDGSException` on rate limits, timeouts, or no results;
    the `web_search` tool turns that into an error message for the model.
    """
    from ddgs import DDGS  # Imported here so tests and the main agent don't need it loaded.

    hits = DDGS().text(query, max_results=max_results)
    return [SearchResult(title=h.get("title", ""), url=h.get("href", ""), snippet=h.get("body", "")) for h in hits]
