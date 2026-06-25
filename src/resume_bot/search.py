from __future__ import annotations

import logging
from typing import Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from ddgs import DDGS
from ddgs.exceptions import DDGSException, TimeoutException

from resume_bot.models import SearchResult

logger = logging.getLogger(__name__)


class SearchProvider(Protocol):
    def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        ...


class UrlChecker(Protocol):
    def is_active(self, url: str) -> bool:
        ...


class HttpUrlChecker:
    def __init__(self, timeout: int = 8) -> None:
        self.timeout = timeout

    def is_active(self, url: str) -> bool:
        request = Request(
            url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
                )
            },
        )
        try:
            with urlopen(request, timeout=self.timeout) as response:
                status_code = response.status
                body = response.read(5000).decode("utf-8", errors="ignore").lower()
        except HTTPError as exc:
            logger.info("Job URL is not active: %s returned %s", url, exc.code)
            return False
        except URLError as exc:
            logger.warning("Could not validate job URL %r: %s", url, exc)
            return False
        if status_code >= 400:
            logger.info("Job URL is not active: %s returned %s", url, status_code)
            return False
        inactive_markers = (
            "page not found",
            "this page doesn",
            "this job is no longer available",
            "job not found",
            "no longer accepting applications",
        )
        return not any(marker in body for marker in inactive_markers)


class FreeSearchProvider:
    def __init__(self, backend: str = "duckduckgo,brave,bing", timeout: int = 10) -> None:
        self.backend = backend
        self.timeout = timeout

    def search(self, query: str, max_results: int = 5) -> list[SearchResult]:
        try:
            with DDGS(timeout=self.timeout) as ddgs:
                raw_results = ddgs.text(
                    query,
                    max_results=max_results,
                    backend=self.backend,
                )
        except TimeoutException as exc:
            logger.warning("Search failed for query %r: %s", query, exc)
            return []
        except DDGSException as exc:
            if "no results found" in str(exc).lower():
                logger.info("Search returned no results for query %r", query)
            else:
                logger.warning("Search failed for query %r: %s", query, exc)
            return []
        return [
            SearchResult(
                title=str(item.get("title", "")).strip(),
                url=str(item.get("href", "")).strip(),
                snippet=str(item.get("body", "")).strip(),
                source="ddgs",
            )
            for item in raw_results
            if item.get("href")
        ]
