"""Google Search connector for fetching search results."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import List, Optional

from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from config.settings import get_settings
from connectors.base import ConnectorAuthError, ConnectorError, ConnectorNetworkError
from connectors.web_extractor import WebExtractor
from data.loaders import Document, document_from_text
from utils.logging import get_logger
from utils.sanitize import sanitize_api_key

LOGGER = get_logger("google_search")


@dataclass
class SearchResult:
    """Individual search result."""

    title: str
    url: str
    snippet: str
    position: int


class GoogleSearchConnector:
    """
    Query Google Custom Search API and extract results.

    Supports two modes:
    - Snippet mode: Returns title + snippet only
    - Full content mode: Fetches full page text from result URLs
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        search_engine_id: Optional[str] = None,
        fetch_full_content: Optional[bool] = None,
        web_extractor: Optional[WebExtractor] = None,
    ):
        """
        Initialize Google Search connector.

        Args:
            api_key: Google API key (default: from settings)
            search_engine_id: Custom Search Engine ID (default: from settings)
            fetch_full_content: Whether to fetch full page content (default: from settings)
            web_extractor: WebExtractor instance for full content mode
        """
        settings = get_settings()

        self.api_key = api_key or settings.google_api_key
        self.search_engine_id = search_engine_id or settings.google_search_engine_id
        self.fetch_full_content = (
            fetch_full_content if fetch_full_content is not None else settings.google_fetch_full_content
        )

        if not self.api_key:
            raise ConnectorAuthError("GOOGLE_API_KEY is required for Google Search connector")

        if not self.search_engine_id:
            raise ConnectorAuthError("GOOGLE_SEARCH_ENGINE_ID is required for Google Search connector")

        # Initialize Google Custom Search service
        try:
            self.service = build("customsearch", "v1", developerKey=self.api_key)
        except Exception as exc:
            raise ConnectorError(f"Failed to initialize Google Search service: {exc}") from exc

        # Initialize web extractor if full content mode enabled
        if self.fetch_full_content and web_extractor is None:
            self.web_extractor = WebExtractor()
        else:
            self.web_extractor = web_extractor

        # SECURITY: Sanitize API keys in logs
        LOGGER.debug(
            "Initialized GoogleSearchConnector (api_key=%s, fetch_full_content=%s)",
            sanitize_api_key(self.api_key),
            self.fetch_full_content,
        )

    def search(self, query: str, max_results: int = 10) -> List[SearchResult]:
        """
        Execute search query and return results.

        Args:
            query: Search query string
            max_results: Maximum number of results to return (1-100)

        Returns:
            List of SearchResult objects

        Raises:
            ConnectorError: On search failures
            ConnectorAuthError: On authentication errors
            ConnectorNetworkError: On network errors
        """
        if not query or not query.strip():
            raise ConnectorError("Search query cannot be empty")

        if max_results < 1 or max_results > 100:
            raise ConnectorError("max_results must be between 1 and 100")

        results: List[SearchResult] = []
        start_index = 1

        # Google Custom Search API returns max 10 results per request
        while len(results) < max_results:
            num_to_fetch = min(10, max_results - len(results))

            try:
                LOGGER.debug("Searching Google for: %s (start=%d, num=%d)", query, start_index, num_to_fetch)

                response = (
                    self.service.cse()
                    .list(
                        q=query,
                        cx=self.search_engine_id,
                        num=num_to_fetch,
                        start=start_index,
                    )
                    .execute()
                )

            except HttpError as exc:
                if exc.resp.status == 401 or exc.resp.status == 403:
                    raise ConnectorAuthError(f"Google Search authentication failed: {exc}") from exc
                else:
                    raise ConnectorNetworkError(f"Google Search API error: {exc}") from exc

            except Exception as exc:
                raise ConnectorError(f"Google Search failed: {exc}") from exc

            # Extract results
            items = response.get("items", [])

            if not items:
                LOGGER.debug("No more results found")
                break

            for idx, item in enumerate(items):
                if len(results) >= max_results:
                    break
                result = SearchResult(
                    title=item.get("title", ""),
                    url=item.get("link", ""),
                    snippet=item.get("snippet", ""),
                    position=len(results) + 1,
                )
                results.append(result)

            # Check if more results are available
            search_info = response.get("searchInformation", {})
            total_results = int(search_info.get("totalResults", 0))

            if start_index + num_to_fetch > total_results:
                LOGGER.debug("Reached end of results (total=%d)", total_results)
                break

            start_index += num_to_fetch

        LOGGER.info("Found %d search results for: %s", len(results), query)
        return results

    def fetch(self, query: str, max_results: int = 10) -> List[Document]:
        """
        Search and convert results to Documents.

        Args:
            query: Search query string
            max_results: Maximum number of results to return

        Returns:
            List of Document objects

        Raises:
            ConnectorError: On search or extraction failures
        """
        settings = get_settings()
        max_results = min(max_results, settings.google_max_results)

        # Execute search
        search_results = self.search(query, max_results)

        if not search_results:
            LOGGER.warning("No search results found for: %s", query)
            return []

        documents: List[Document] = []

        # Convert results to documents
        if self.fetch_full_content:
            documents = self._fetch_full_content_mode(search_results, query)
        else:
            documents = self._fetch_snippet_mode(search_results, query)

        LOGGER.info("Created %d documents from search results", len(documents))
        return documents

    def _fetch_snippet_mode(self, results: List[SearchResult], query: str) -> List[Document]:
        """
        Create documents from search result snippets.

        Args:
            results: Search results
            query: Original search query

        Returns:
            List of Documents
        """
        documents: List[Document] = []

        for result in results:
            # Build content from title and snippet
            content = f"# {result.title}\n\n{result.snippet}"

            metadata = {
                "source_type": "google_search",
                "source_url": result.url,
                "search_query": query,
                "search_position": result.position,
                "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "title": result.title,
                "mode": "snippet",
            }

            doc_name = f"google:{result.position}:{result.url}"

            doc = document_from_text(name=doc_name, text=content, extra_metadata=metadata)
            documents.append(doc)

        return documents

    def _fetch_full_content_mode(self, results: List[SearchResult], query: str) -> List[Document]:
        """
        Fetch full content from search result URLs.

        Args:
            results: Search results
            query: Original search query

        Returns:
            List of Documents with full content
        """
        documents: List[Document] = []

        for result in results:
            try:
                LOGGER.debug("Fetching full content from: %s", result.url)

                # Use WebExtractor to fetch full page content
                doc = self.web_extractor.fetch(result.url)

                # Add search-specific metadata
                doc.metadata["source_type"] = "google_search"
                doc.metadata["search_query"] = query
                doc.metadata["search_position"] = result.position
                doc.metadata["search_snippet"] = result.snippet
                doc.metadata["mode"] = "full_content"

                documents.append(doc)

            except Exception as exc:
                LOGGER.warning(
                    "Failed to fetch full content from %s (position %d): %s",
                    result.url,
                    result.position,
                    exc,
                )

                # Fallback to snippet mode for this result
                content = f"# {result.title}\n\n{result.snippet}"

                metadata = {
                    "source_type": "google_search",
                    "source_url": result.url,
                    "search_query": query,
                    "search_position": result.position,
                    "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                    "title": result.title,
                    "mode": "snippet_fallback",
                    "fetch_error": str(exc),
                }

                doc_name = f"google:{result.position}:{result.url}"
                doc = document_from_text(name=doc_name, text=content, extra_metadata=metadata)
                documents.append(doc)

        return documents


__all__ = ["GoogleSearchConnector", "SearchResult"]
