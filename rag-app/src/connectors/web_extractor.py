"""Generic web content extraction using trafilatura and BeautifulSoup."""

from __future__ import annotations

import re
import time
from collections import OrderedDict
from typing import Dict, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup

from config.settings import get_settings
from connectors.base import (
    ConnectorError,
    ConnectorNetworkError,
    ConnectorTimeoutError,
)
from connectors.url_validator import SSRFProtectionError, validate_url_safe
from data.loaders import Document, document_from_text
from utils.logging import get_logger

# Try importing trafilatura (primary extraction method)
try:
    import trafilatura
    HAS_TRAFILATURA = True
except ImportError:
    HAS_TRAFILATURA = False

LOGGER = get_logger("web_extractor")

# Import cache manager (lazy import to avoid circular dependencies)
CacheManager = None


def _get_cache_manager():
    """Lazy import of CacheManager."""
    global CacheManager
    if CacheManager is None:
        from connectors.cache import CacheManager as CM

        CacheManager = CM
    return CacheManager


# Maximum size for robots.txt cache (LRU)
MAX_ROBOTS_CACHE_SIZE = 1000


class WebExtractor:
    """
    Extract clean text content from web URLs.

    Uses trafilatura as primary method with BeautifulSoup fallback.
    Respects robots.txt and handles common web scraping errors.
    """

    def __init__(
        self,
        user_agent: Optional[str] = None,
        timeout: Optional[int] = None,
        max_retries: Optional[int] = None,
        respect_robots_txt: bool = True,
        use_cache: Optional[bool] = None,
        allow_private_ips: bool = False,
    ):
        """
        Initialize WebExtractor.

        Args:
            user_agent: Custom user agent string
            timeout: Request timeout in seconds
            max_retries: Maximum number of retry attempts
            respect_robots_txt: Whether to check robots.txt before fetching
            use_cache: Whether to use caching (default: from settings)
            allow_private_ips: Allow private IPs (ONLY for testing, security risk!)
        """
        settings = get_settings()
        self.user_agent = user_agent or settings.web_scraper_user_agent
        self.timeout = timeout or settings.web_scraper_timeout_seconds
        self.max_retries = max_retries or settings.web_scraper_max_retries
        self.respect_robots_txt = respect_robots_txt
        self.allow_private_ips = allow_private_ips

        # LRU cache for robots.txt parsers (prevent memory leak)
        self._robots_cache: OrderedDict[str, RobotFileParser] = OrderedDict()

        # Initialize cache
        self.use_cache = use_cache if use_cache is not None else settings.cache_enabled
        if self.use_cache:
            CM = _get_cache_manager()
            self.cache = CM()
        else:
            self.cache = None

    def fetch(self, url: str) -> Document:
        """
        Fetch and extract content from URL.

        Args:
            url: URL to fetch

        Returns:
            Document with extracted content and metadata

        Raises:
            ConnectorError: On fetch or extraction failures
            ConnectorTimeoutError: On timeout
            ConnectorNetworkError: On network errors
            SSRFProtectionError: If URL fails SSRF validation
        """
        # SECURITY: Validate URL for SSRF protection
        try:
            validate_url_safe(url, allow_private=self.allow_private_ips)
        except SSRFProtectionError:
            LOGGER.warning("SSRF protection blocked URL: %s", url)
            raise

        # Check cache first
        if self.use_cache and self.cache:
            cached_doc = self.cache.get("web", url)
            if cached_doc:
                LOGGER.debug("Using cached web content: %s", url)
                return cached_doc

        # Validate URL
        parsed = urlparse(url)
        if not parsed.scheme or not parsed.netloc:
            raise ConnectorError(f"Invalid URL: {url}")

        # Check robots.txt
        if self.respect_robots_txt and not self._can_fetch(url):
            raise ConnectorError(f"Blocked by robots.txt: {url}")

        # Fetch HTML with retries
        html = self._fetch_html(url)

        # Extract content
        extracted = self._extract_content(html, url)

        if not extracted or not extracted.get("text"):
            raise ConnectorError(f"Failed to extract content from {url}")

        # Build metadata
        metadata: Dict[str, str | int | float] = {
            "source_type": "web",
            "source_url": url,
            "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }

        # Add optional metadata
        if extracted.get("title"):
            metadata["title"] = extracted["title"]
        if extracted.get("author"):
            metadata["author"] = extracted["author"]
        if extracted.get("date"):
            metadata["date"] = extracted["date"]
        if extracted.get("hostname"):
            metadata["hostname"] = extracted["hostname"]

        # Create document
        doc_name = f"web:{parsed.netloc}{parsed.path}"
        text = extracted["text"]

        # Add title to text if available
        if extracted.get("title"):
            text = f"# {extracted['title']}\n\n{text}"

        doc = document_from_text(name=doc_name, text=text, extra_metadata=metadata)

        # Cache the document
        if self.use_cache and self.cache:
            self.cache.set("web", url, doc)

        return doc

    def _can_fetch(self, url: str) -> bool:
        """
        Check if URL can be fetched according to robots.txt.

        Args:
            url: URL to check

        Returns:
            True if allowed, False otherwise
        """
        parsed = urlparse(url)
        base_url = f"{parsed.scheme}://{parsed.netloc}"

        # Check cache (LRU with max size)
        if base_url in self._robots_cache:
            # Move to end (most recently used)
            self._robots_cache.move_to_end(base_url)
            rp = self._robots_cache[base_url]
        else:
            robots_url = f"{base_url}/robots.txt"
            rp = RobotFileParser()
            rp.set_url(robots_url)

            try:
                rp.read()
            except Exception as exc:
                LOGGER.debug("Failed to fetch robots.txt from %s: %s", base_url, exc)
                # Allow if robots.txt is not accessible
                return True

            # Add to cache with LRU eviction
            self._robots_cache[base_url] = rp
            if len(self._robots_cache) > MAX_ROBOTS_CACHE_SIZE:
                # Remove oldest entry
                self._robots_cache.popitem(last=False)

        return rp.can_fetch(self.user_agent, url)

    def _fetch_html(self, url: str) -> str:
        """
        Fetch HTML content from URL with retries.

        Args:
            url: URL to fetch

        Returns:
            HTML content as string

        Raises:
            ConnectorTimeoutError: On timeout
            ConnectorNetworkError: On network errors
            ConnectorError: On other errors
        """
        headers = {"User-Agent": self.user_agent}

        last_error: Optional[Exception] = None
        for attempt in range(self.max_retries):
            try:
                response = requests.get(
                    url,
                    headers=headers,
                    timeout=self.timeout,
                    allow_redirects=True,
                )
                response.raise_for_status()

                # SECURITY: Validate content-type before processing
                content_type = response.headers.get("Content-Type", "").lower()
                if content_type and not any(
                    ct in content_type for ct in ["text/html", "text/plain", "application/xhtml"]
                ):
                    LOGGER.warning("Unexpected content-type for %s: %s", url, content_type)
                    # Still allow, but log warning

                return response.text

            except requests.Timeout as exc:
                last_error = exc
                LOGGER.warning("Timeout fetching %s (attempt %d/%d)", url, attempt + 1, self.max_retries)
                if attempt < self.max_retries - 1:
                    time.sleep(1 * (attempt + 1))  # Exponential backoff

            except requests.RequestException as exc:
                last_error = exc
                LOGGER.warning(
                    "Network error fetching %s (attempt %d/%d): %s",
                    url,
                    attempt + 1,
                    self.max_retries,
                    exc,
                )
                if attempt < self.max_retries - 1:
                    time.sleep(1 * (attempt + 1))

        # All retries failed
        if isinstance(last_error, requests.Timeout):
            raise ConnectorTimeoutError(f"Timeout fetching {url} after {self.max_retries} attempts")
        elif isinstance(last_error, requests.RequestException):
            raise ConnectorNetworkError(f"Network error fetching {url}: {last_error}")
        else:
            raise ConnectorError(f"Failed to fetch {url}: {last_error}")

    def _extract_content(self, html: str, url: str) -> Dict[str, str]:
        """
        Extract content from HTML using trafilatura or BeautifulSoup.

        Args:
            html: HTML content
            url: Source URL (for metadata extraction)

        Returns:
            Dict with 'text', 'title', 'author', 'date', 'hostname'
        """
        # Try trafilatura first (better at extracting main content)
        if HAS_TRAFILATURA:
            try:
                extracted = self._extract_with_trafilatura(html, url)
                if extracted and extracted.get("text"):
                    LOGGER.debug("Extracted content using trafilatura")
                    return extracted
            except Exception as exc:
                LOGGER.warning("Trafilatura extraction failed: %s", exc)

        # Fallback to BeautifulSoup
        LOGGER.debug("Falling back to BeautifulSoup extraction")
        return self._extract_with_beautifulsoup(html, url)

    def _extract_with_trafilatura(self, html: str, url: str) -> Dict[str, str]:
        """Extract content using trafilatura."""
        # Extract main content
        text = trafilatura.extract(
            html,
            include_comments=False,
            include_tables=True,
            no_fallback=False,
        )

        if not text:
            return {}

        # Extract metadata
        metadata = trafilatura.extract_metadata(html, default_url=url)

        result: Dict[str, str] = {"text": text.strip()}

        if metadata:
            if metadata.title:
                result["title"] = metadata.title
            if metadata.author:
                result["author"] = metadata.author
            if metadata.date:
                result["date"] = metadata.date
            if metadata.hostname:
                result["hostname"] = metadata.hostname

        return result

    def _extract_with_beautifulsoup(self, html: str, url: str) -> Dict[str, str]:
        """Extract content using BeautifulSoup (fallback method)."""
        soup = BeautifulSoup(html, "lxml")

        # Remove script and style elements
        for element in soup(["script", "style", "nav", "footer", "header", "aside"]):
            element.decompose()

        # Try to find main content area
        main_content = None
        for tag in ["main", "article", "div[role='main']", ".content", "#content"]:
            main_content = soup.select_one(tag)
            if main_content:
                break

        # Use body if main content not found
        if not main_content:
            main_content = soup.body or soup

        # Extract text
        text = main_content.get_text(separator="\n", strip=True)

        # Clean up whitespace
        text = re.sub(r"\n\s*\n\s*\n+", "\n\n", text)  # Multiple newlines → double newline
        text = text.strip()

        # Extract metadata
        result: Dict[str, str] = {"text": text}

        # Try to find title
        title_tag = soup.find("title")
        if title_tag:
            result["title"] = title_tag.get_text(strip=True)

        # Try to find meta author
        author_tag = soup.find("meta", attrs={"name": "author"})
        if author_tag and author_tag.get("content"):
            result["author"] = author_tag["content"]

        # Try to find meta date
        date_tag = soup.find("meta", attrs={"property": "article:published_time"}) or soup.find(
            "meta", attrs={"name": "date"}
        )
        if date_tag and date_tag.get("content"):
            result["date"] = date_tag["content"]

        # Extract hostname from URL
        parsed = urlparse(url)
        result["hostname"] = parsed.netloc

        return result


__all__ = ["WebExtractor"]
