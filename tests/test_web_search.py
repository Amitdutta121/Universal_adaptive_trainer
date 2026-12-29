"""Web search for the professor agent (ADR-082)."""

from __future__ import annotations

import httpx
import pytest

from app.errors import DomainRuleError
from app.web_search import search_web

DDG_HTML = """
<html><body>
<a class="result__a" href="https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.edu%2Fmcts">
MCTS lecture notes</a>
<a class="result__snippet">Monte Carlo tree search for games.</a>
<a class="result__a" href="https://example.org/pathfinding">A* pathfinding</a>
<span class="result__snippet">Heuristic search overview.</span>
</body></html>
"""


def test_search_web_parses_duckduckgo_html() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert "html.duckduckgo.com" in str(request.url)
        return httpx.Response(200, text=DDG_HTML)

    transport = httpx.MockTransport(handler)
    with httpx.Client(transport=transport) as client:
        found = search_web("MCTS games", max_results=5, client=client)

    assert found.query == "MCTS games"
    assert [(h.title, h.url, h.snippet) for h in found.hits] == [
        ("MCTS lecture notes", "https://example.edu/mcts", "Monte Carlo tree search for games."),
        ("A* pathfinding", "https://example.org/pathfinding", "Heuristic search overview."),
    ]


def test_search_web_refuses_an_empty_query() -> None:
    with pytest.raises(DomainRuleError, match="search query"):
        search_web("  ")


def test_search_web_reports_a_network_failure() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("offline")

    with (
        httpx.Client(transport=httpx.MockTransport(handler)) as client,
        pytest.raises(DomainRuleError, match="Web search failed"),
    ):
        search_web("anything", client=client)
