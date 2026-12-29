"""Web search for the professor agent: find readings and references on the open web.

Uses DuckDuckGo's HTML results over ``httpx`` (no API key). Injectable for tests. Does not
import pages into the course: the agent shows links; the professor attaches files or a YouTube
URL when they want material saved.
"""

from __future__ import annotations

import logging
import re
from html import unescape
from urllib.parse import parse_qs, unquote, urlparse

import httpx
from pydantic import BaseModel, Field

from app.errors import DomainRuleError

logger = logging.getLogger(__name__)

_DDG_HTML = "https://html.duckduckgo.com/html/"
_USER_AGENT = "AdaptiveTrainer/0.1 (+course-assistant web search)"
_LINK = re.compile(
    r'class="result__a"[^>]*href="(?P<href>[^"]+)"[^>]*>(?P<title>.*?)</a>',
    re.IGNORECASE | re.DOTALL,
)
_SNIPPET = re.compile(
    r'class="result__snippet"[^>]*>(?P<snippet>.*?)</(?:a|td|div|span)>',
    re.IGNORECASE | re.DOTALL,
)
_TAG = re.compile(r"<[^>]+>")


class SearchHit(BaseModel):
    title: str
    url: str
    snippet: str = ""


class WebSearchResults(BaseModel):
    query: str
    hits: list[SearchHit] = Field(default_factory=list)


def _plain(html: str) -> str:
    return unescape(_TAG.sub("", html)).strip()


def _unwrap(href: str) -> str:
    """DuckDuckGo wraps outbound links; prefer the real target when present."""
    parsed = urlparse(unescape(href))
    qs = parse_qs(parsed.query)
    if qs.get("uddg"):
        return unquote(qs["uddg"][0])
    return unescape(href)


def search_web(
    query: str,
    *,
    max_results: int = 5,
    client: httpx.Client | None = None,
) -> WebSearchResults:
    """Search the open web for ``query``; return up to ``max_results`` hits.

    Raises:
        DomainRuleError: empty query, or the search request failed.
    """
    text = query.strip()
    if not text:
        raise DomainRuleError("Give a search query.")
    limit = max(1, min(max_results, 10))
    own = client is None
    headers = {"User-Agent": _USER_AGENT}
    http = client or httpx.Client(timeout=20.0, follow_redirects=True, headers=headers)
    try:
        try:
            response = http.post(_DDG_HTML, data={"q": text})
            response.raise_for_status()
        except httpx.HTTPError as exc:
            logger.warning("web search failed for %r: %s", text, exc)
            raise DomainRuleError(
                "Web search failed.",
                detail=str(exc) or "The search service did not respond.",
            ) from exc
        hits: list[SearchHit] = []
        matches = list(_LINK.finditer(response.text))
        for index, match in enumerate(matches):
            url = _unwrap(match.group("href"))
            title = _plain(match.group("title") or "")
            if not url or not title or not url.startswith("http"):
                continue
            end = matches[index + 1].start() if index + 1 < len(matches) else len(response.text)
            snip = _SNIPPET.search(response.text, match.end(), end)
            hits.append(
                SearchHit(
                    title=title,
                    url=url,
                    snippet=_plain(snip.group("snippet")) if snip else "",
                )
            )
            if len(hits) >= limit:
                break
        return WebSearchResults(query=text, hits=hits)
    finally:
        if own:
            http.close()
