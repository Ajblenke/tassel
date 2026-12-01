"""Tests for the search backends and the web_search tool. No network: the ddgs client is replaced."""

import ddgs
from ddgs.exceptions import RatelimitException

from agent.researcher import make_web_search_tool
from agent.search import duckduckgo_search


class FakeDDGS:
    def text(self, query, max_results):
        return [{"title": "ReAct", "href": "https://example.edu/react", "body": "Reasoning and acting."}][:max_results]


def test_duckduckgo_results_use_our_field_names(monkeypatch):
    monkeypatch.setattr(ddgs, "DDGS", FakeDDGS)
    assert duckduckgo_search("react", 5) == [
        {"title": "ReAct", "url": "https://example.edu/react", "snippet": "Reasoning and acting."}
    ]


def test_search_failure_becomes_an_error_message():
    def rate_limited(query, max_results):
        raise RatelimitException("202 Ratelimit")

    result = make_web_search_tool(rate_limited).invoke({"query": "react"})
    assert result.startswith("Error: web search failed") and "Ratelimit" in result
