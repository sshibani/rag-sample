"""Wikipedia connector for fetching article content."""

from __future__ import annotations

import threading
import time
from collections import deque
from typing import Dict, Optional
from urllib.parse import quote

import mwparserfromhell
import requests

from config.settings import get_settings
from connectors.base import (
    ConnectorError,
    ConnectorNetworkError,
    ConnectorRateLimitError,
    ConnectorTimeoutError,
)
from data.loaders import Document, document_from_text
from utils.logging import get_logger

LOGGER = get_logger("wikipedia")

# Import cache manager (lazy import to avoid circular dependencies)
CacheManager = None


def _get_cache_manager():
    """Lazy import of CacheManager."""
    global CacheManager
    if CacheManager is None:
        from connectors.cache import CacheManager as CM

        CacheManager = CM
    return CacheManager


class RateLimiter:
    """
    Thread-safe rate limiter using sliding window.

    Tracks request timestamps and enforces limit per minute.
    """

    def __init__(self, max_requests_per_minute: int):
        """
        Initialize rate limiter.

        Args:
            max_requests_per_minute: Maximum allowed requests per minute
        """
        if max_requests_per_minute <= 0:
            raise ValueError("max_requests_per_minute must be positive")

        self.max_requests = max_requests_per_minute
        self.window_seconds = 60
        self.requests: deque[float] = deque()
        self._lock = threading.Lock()  # Thread safety

    def acquire(self) -> None:
        """
        Acquire permission to make a request (thread-safe).

        Blocks if rate limit would be exceeded.

        Raises:
            ConnectorRateLimitError: If unable to acquire after waiting
        """
        with self._lock:
            now = time.time()

            # Remove requests outside the window
            while self.requests and self.requests[0] < now - self.window_seconds:
                self.requests.popleft()

            # Check if we're at the limit
            if len(self.requests) >= self.max_requests:
                # Calculate wait time
                oldest_request = self.requests[0]
                wait_time = (oldest_request + self.window_seconds) - now

                if wait_time > 0:
                    # Cap wait time to prevent denial of service
                    max_wait = self.window_seconds * 2
                    if wait_time > max_wait:
                        raise ConnectorRateLimitError(
                            f"Rate limit exceeded, required wait {wait_time:.1f}s exceeds max {max_wait}s"
                        )

                    LOGGER.debug("Rate limit reached, waiting %.2f seconds", wait_time)
                    time.sleep(wait_time)

                    # Clean up again after waiting
                    now = time.time()
                    while self.requests and self.requests[0] < now - self.window_seconds:
                        self.requests.popleft()

            # Record this request with current timestamp
            self.requests.append(time.time())


class WikipediaConnector:
    """
    Fetch and parse Wikipedia articles via API.

    Uses the MediaWiki API to fetch article content and extracts
    clean text from wikitext markup.
    """

    def __init__(
        self,
        language: Optional[str] = None,
        user_agent: Optional[str] = None,
        rate_limiter: Optional[RateLimiter] = None,
        use_cache: Optional[bool] = None,
    ):
        """
        Initialize Wikipedia connector.

        Args:
            language: Wikipedia language code (default: from settings)
            user_agent: Custom user agent (default: from settings)
            rate_limiter: Custom rate limiter (default: created from settings)
            use_cache: Whether to use caching (default: from settings)
        """
        settings = get_settings()
        self.language = language or settings.wikipedia_language
        self.user_agent = user_agent or settings.web_scraper_user_agent
        self.base_url = f"https://{self.language}.wikipedia.org/w/api.php"

        # Initialize rate limiter
        if rate_limiter is None:
            rate_limiter = RateLimiter(settings.rate_limit_wikipedia)
        self.rate_limiter = rate_limiter

        # Initialize cache
        self.use_cache = use_cache if use_cache is not None else settings.cache_enabled
        if self.use_cache:
            CM = _get_cache_manager()
            self.cache = CM()
        else:
            self.cache = None

        LOGGER.debug(
            "Initialized WikipediaConnector for language: %s (cache=%s)",
            self.language,
            self.use_cache,
        )

    def fetch(self, title: str, include_html: bool = False) -> Document:
        """
        Fetch Wikipedia article by title.

        Args:
            title: Article title (e.g., "Python (programming language)")
            include_html: Whether to include parsed HTML for link extraction

        Returns:
            Document with article content and metadata

        Raises:
            ConnectorError: If article not found or fetch fails
            ConnectorRateLimitError: If rate limit exceeded
            ConnectorTimeoutError: On timeout
            ConnectorNetworkError: On network errors
        """
        # Check cache first
        if self.use_cache and self.cache:
            source_id = f"{self.language}:{title}"
            cached_doc = self.cache.get("wikipedia", source_id)
            if cached_doc:
                LOGGER.debug("Using cached Wikipedia article: %s", title)
                return cached_doc

        # Acquire rate limit permission
        self.rate_limiter.acquire()

        # Fetch article content
        article_data = self._fetch_article_content(title)

        if not article_data:
            raise ConnectorError(f"Article not found: {title}")

        # Parse wikitext to plain text
        text = self._parse_wikitext(article_data["content"])

        if not text:
            raise ConnectorError(f"Failed to extract text from article: {title}")

        # Build metadata
        page_id = article_data.get("pageid")
        article_url = self._build_article_url(title)

        metadata: Dict[str, str | int | float] = {
            "source_type": "wikipedia",
            "source_url": article_url,
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "language": self.language,
            "title": article_data.get("title", title),
        }

        if page_id:
            metadata["page_id"] = page_id

        # Extract categories if available
        if "categories" in article_data:
            categories = [cat["title"].replace("Category:", "") for cat in article_data["categories"]]
            metadata["categories"] = ",".join(categories)

        # Fetch parsed HTML if requested (for link extraction)
        if include_html:
            try:
                html_content = self._fetch_parsed_html(title)
                if html_content:
                    metadata["page_html"] = html_content
            except Exception as e:
                LOGGER.warning("Failed to fetch HTML for %s: %s", title, e)

        # Create document
        doc_name = f"wikipedia:{self.language}:{title}"

        # Add title to content
        full_text = f"# {article_data.get('title', title)}\n\n{text}"

        doc = document_from_text(name=doc_name, text=full_text, extra_metadata=metadata)

        # Cache the document
        if self.use_cache and self.cache:
            source_id = f"{self.language}:{title}"
            self.cache.set("wikipedia", source_id, doc)

        return doc

    def _fetch_article_content(self, title: str) -> Dict:
        """
        Fetch article content from Wikipedia API.

        Args:
            title: Article title

        Returns:
            Dict with page content and metadata

        Raises:
            ConnectorError: On API errors
            ConnectorTimeoutError: On timeout
            ConnectorNetworkError: On network errors
        """
        params = {
            "action": "query",
            "format": "json",
            "titles": title,
            "prop": "revisions|categories",
            "rvprop": "content",
            "rvslots": "main",
            "redirects": 1,  # Follow redirects
        }

        headers = {"User-Agent": self.user_agent}

        try:
            response = requests.get(
                self.base_url,
                params=params,
                headers=headers,
                timeout=10,
            )
            response.raise_for_status()

        except requests.Timeout as exc:
            raise ConnectorTimeoutError(f"Timeout fetching Wikipedia article: {title}") from exc
        except requests.RequestException as exc:
            raise ConnectorNetworkError(f"Network error fetching Wikipedia article: {exc}") from exc

        data = response.json()

        # Check for API errors
        if "error" in data:
            error_info = data["error"]
            raise ConnectorError(f"Wikipedia API error: {error_info.get('info', 'Unknown error')}")

        # Extract page data
        pages = data.get("query", {}).get("pages", {})

        if not pages:
            raise ConnectorError(f"No page data returned for: {title}")

        # Get first (and only) page
        page = next(iter(pages.values()))

        # Check if page exists
        if "missing" in page:
            raise ConnectorError(f"Article not found: {title}")

        # Extract content
        revisions = page.get("revisions", [])
        if not revisions:
            raise ConnectorError(f"No content available for: {title}")

        content = revisions[0].get("slots", {}).get("main", {}).get("*", "")

        return {
            "pageid": page.get("pageid"),
            "title": page.get("title"),
            "content": content,
            "categories": page.get("categories", []),
        }

    def _parse_wikitext(self, wikitext: str) -> str:
        """
        Parse wikitext to plain text.

        Args:
            wikitext: Raw wikitext content

        Returns:
            Clean plain text
        """
        try:
            # Parse wikitext
            parsed = mwparserfromhell.parse(wikitext)

            # Strip wiki markup to get plain text
            text = parsed.strip_code()

            # Clean up formatting
            # Remove multiple blank lines
            lines = [line.strip() for line in text.split("\n")]
            lines = [line for line in lines if line]  # Remove empty lines

            # Join with double newlines for paragraph separation
            text = "\n\n".join(lines)

            return text.strip()

        except Exception as exc:
            LOGGER.warning("Failed to parse wikitext: %s", exc)
            # Return raw text as fallback
            return wikitext

    def _build_article_url(self, title: str) -> str:
        """
        Build full Wikipedia article URL.

        Args:
            title: Article title

        Returns:
            Full article URL
        """
        encoded_title = quote(title.replace(" ", "_"))
        return f"https://{self.language}.wikipedia.org/wiki/{encoded_title}"

    def _fetch_parsed_html(self, title: str) -> str:
        """
        Fetch parsed HTML from Wikipedia parse API.

        Args:
            title: Article title

        Returns:
            Parsed HTML content

        Raises:
            ConnectorError: On API errors
            ConnectorTimeoutError: On timeout
            ConnectorNetworkError: On network errors
        """
        params = {
            "action": "parse",
            "format": "json",
            "page": title,
            "prop": "text",
            "disableeditsection": 1,
            "disabletoc": 1,
        }

        headers = {"User-Agent": self.user_agent}

        try:
            response = requests.get(
                self.base_url,
                params=params,
                headers=headers,
                timeout=10,
            )
            response.raise_for_status()

        except requests.Timeout as exc:
            raise ConnectorTimeoutError(f"Timeout fetching HTML for: {title}") from exc
        except requests.RequestException as exc:
            raise ConnectorNetworkError(f"Network error fetching HTML: {exc}") from exc

        data = response.json()

        # Check for API errors
        if "error" in data:
            error_info = data["error"]
            raise ConnectorError(
                f"Wikipedia API error: {error_info.get('info', 'Unknown error')}"
            )

        # Extract HTML
        parse_data = data.get("parse", {})
        html_data = parse_data.get("text", {})

        if isinstance(html_data, dict):
            html_content = html_data.get("*", "")
        else:
            html_content = str(html_data)

        return html_content


__all__ = ["WikipediaConnector", "RateLimiter"]
