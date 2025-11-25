"""Tests for GoogleSearchConnector class."""

from __future__ import annotations

from unittest.mock import MagicMock, Mock, patch

import pytest
import responses
from googleapiclient.errors import HttpError

from connectors.base import ConnectorAuthError, ConnectorError, ConnectorNetworkError
from connectors.google_search import GoogleSearchConnector, SearchResult
from connectors.web_extractor import WebExtractor


# Sample Google Search API response
SAMPLE_SEARCH_RESPONSE = {
    "items": [
        {
            "title": "Python Programming Language",
            "link": "https://www.python.org",
            "snippet": "Python is a high-level programming language...",
        },
        {
            "title": "Learn Python Tutorial",
            "link": "https://example.com/python-tutorial",
            "snippet": "Complete guide to learning Python programming...",
        },
        {
            "title": "Python Documentation",
            "link": "https://docs.python.org",
            "snippet": "Official Python documentation and guides...",
        },
    ],
    "searchInformation": {
        "totalResults": "1000000",
    },
}

EMPTY_SEARCH_RESPONSE = {
    "searchInformation": {
        "totalResults": "0",
    },
}


class TestGoogleSearchConnector:
    """Test suite for GoogleSearchConnector."""

    @pytest.fixture
    def mock_service(self):
        """Create mock Google Custom Search service."""
        with patch("connectors.google_search.build") as mock_build:
            mock_service = Mock()
            mock_cse = Mock()
            mock_list = Mock()

            mock_service.cse.return_value = mock_cse
            mock_cse.list.return_value = mock_list
            mock_list.execute.return_value = SAMPLE_SEARCH_RESPONSE

            mock_build.return_value = mock_service

            yield mock_service

    @pytest.fixture
    def connector(self, mock_service):
        """Create GoogleSearchConnector instance for testing."""
        return GoogleSearchConnector(
            api_key="test-api-key",
            search_engine_id="test-engine-id",
            fetch_full_content=False,
        )

    def test_initialization_success(self, mock_service) -> None:
        """Test successful connector initialization."""
        connector = GoogleSearchConnector(
            api_key="test-api-key",
            search_engine_id="test-engine-id",
        )

        assert connector.api_key == "test-api-key"
        assert connector.search_engine_id == "test-engine-id"
        assert connector.fetch_full_content is False

    def test_initialization_missing_api_key(self) -> None:
        """Test error when API key is missing."""
        with patch("connectors.google_search.get_settings") as mock_settings:
            mock_settings.return_value.google_api_key = None
            mock_settings.return_value.google_search_engine_id = "test-engine-id"

            with pytest.raises(ConnectorAuthError, match="GOOGLE_API_KEY is required"):
                GoogleSearchConnector()

    def test_initialization_missing_engine_id(self) -> None:
        """Test error when search engine ID is missing."""
        with patch("connectors.google_search.get_settings") as mock_settings:
            mock_settings.return_value.google_api_key = "test-key"
            mock_settings.return_value.google_search_engine_id = None

            with pytest.raises(ConnectorAuthError, match="GOOGLE_SEARCH_ENGINE_ID is required"):
                GoogleSearchConnector()

    def test_search_success(self, connector: GoogleSearchConnector) -> None:
        """Test successful search."""
        results = connector.search("Python programming", max_results=3)

        assert len(results) == 3
        assert all(isinstance(r, SearchResult) for r in results)
        assert results[0].title == "Python Programming Language"
        assert results[0].url == "https://www.python.org"
        assert "high-level" in results[0].snippet
        assert results[0].position == 1
        assert results[1].position == 2
        assert results[2].position == 3

    def test_search_empty_query(self, connector: GoogleSearchConnector) -> None:
        """Test error on empty query."""
        with pytest.raises(ConnectorError, match="Search query cannot be empty"):
            connector.search("", max_results=10)

        with pytest.raises(ConnectorError, match="Search query cannot be empty"):
            connector.search("   ", max_results=10)

    def test_search_invalid_max_results(self, connector: GoogleSearchConnector) -> None:
        """Test error on invalid max_results."""
        with pytest.raises(ConnectorError, match="must be between 1 and 100"):
            connector.search("test", max_results=0)

        with pytest.raises(ConnectorError, match="must be between 1 and 100"):
            connector.search("test", max_results=101)

    def test_search_no_results(self, mock_service) -> None:
        """Test search with no results."""
        # Mock empty response
        mock_cse = mock_service.cse.return_value
        mock_list = mock_cse.list.return_value
        mock_list.execute.return_value = EMPTY_SEARCH_RESPONSE

        connector = GoogleSearchConnector(
            api_key="test-api-key",
            search_engine_id="test-engine-id",
        )

        results = connector.search("nonexistent query", max_results=10)

        assert len(results) == 0

    def test_search_api_auth_error(self, mock_service) -> None:
        """Test handling of API authentication errors."""
        # Mock 401 error
        mock_cse = mock_service.cse.return_value
        mock_list = mock_cse.list.return_value

        http_error = HttpError(
            resp=MagicMock(status=401),
            content=b"Unauthorized",
        )
        mock_list.execute.side_effect = http_error

        connector = GoogleSearchConnector(
            api_key="invalid-key",
            search_engine_id="test-engine-id",
        )

        with pytest.raises(ConnectorAuthError, match="authentication failed"):
            connector.search("test query", max_results=10)

    def test_search_api_network_error(self, mock_service) -> None:
        """Test handling of API network errors."""
        # Mock 500 error
        mock_cse = mock_service.cse.return_value
        mock_list = mock_cse.list.return_value

        http_error = HttpError(
            resp=MagicMock(status=500),
            content=b"Internal Server Error",
        )
        mock_list.execute.side_effect = http_error

        connector = GoogleSearchConnector(
            api_key="test-key",
            search_engine_id="test-engine-id",
        )

        with pytest.raises(ConnectorNetworkError, match="API error"):
            connector.search("test query", max_results=10)

    def test_fetch_snippet_mode(self, connector: GoogleSearchConnector) -> None:
        """Test fetch in snippet mode."""
        docs = connector.fetch("Python programming", max_results=3)

        assert len(docs) == 3
        assert all(d.metadata["source_type"] == "google_search" for d in docs)
        assert all(d.metadata["mode"] == "snippet" for d in docs)
        assert all("search_query" in d.metadata for d in docs)
        assert all("search_position" in d.metadata for d in docs)

        # Check content includes title and snippet
        assert "Python Programming Language" in docs[0].content
        assert "high-level" in docs[0].content

    @responses.activate
    def test_fetch_full_content_mode(self, mock_service) -> None:
        """Test fetch in full content mode."""
        # Mock web content for each URL
        responses.add(
            responses.GET,
            "https://www.python.org",
            body="<html><body><h1>Python</h1><p>Full content here</p></body></html>",
            status=200,
        )
        responses.add(
            responses.GET,
            "https://example.com/python-tutorial",
            body="<html><body><h1>Tutorial</h1><p>Tutorial content</p></body></html>",
            status=200,
        )
        responses.add(
            responses.GET,
            "https://docs.python.org",
            body="<html><body><h1>Docs</h1><p>Documentation content</p></body></html>",
            status=200,
        )

        # Create connector with full content mode
        connector = GoogleSearchConnector(
            api_key="test-api-key",
            search_engine_id="test-engine-id",
            fetch_full_content=True,
        )

        docs = connector.fetch("Python", max_results=3)

        assert len(docs) == 3
        assert all(d.metadata["source_type"] == "google_search" for d in docs)
        assert all(d.metadata["mode"] == "full_content" for d in docs)

        # Content should be from full page, not just snippet
        assert "Full content here" in docs[0].content or "Python" in docs[0].content

    @responses.activate
    def test_fetch_full_content_with_fallback(self, mock_service) -> None:
        """Test full content mode with fallback to snippet on errors."""
        # Mock: first URL succeeds, second fails (add multiple responses for retries)
        responses.add(
            responses.GET,
            "https://www.python.org",
            body="<html><body><h1>Python</h1><p>Full content</p></body></html>",
            status=200,
        )
        # Add multiple 404 responses for retry attempts
        for _ in range(3):
            responses.add(
                responses.GET,
                "https://example.com/python-tutorial",
                status=404,
            )
        responses.add(
            responses.GET,
            "https://docs.python.org",
            body="<html><body><h1>Docs</h1><p>Doc content</p></body></html>",
            status=200,
        )

        # Create WebExtractor with no retries to speed up test
        from connectors.web_extractor import WebExtractor
        web_extractor = WebExtractor(max_retries=1, respect_robots_txt=False, use_cache=False)

        connector = GoogleSearchConnector(
            api_key="test-api-key",
            search_engine_id="test-engine-id",
            fetch_full_content=True,
            web_extractor=web_extractor,
        )

        docs = connector.fetch("Python", max_results=3)

        assert len(docs) == 3

        # Second doc should have fallback mode
        assert docs[1].metadata["mode"] == "snippet_fallback"
        assert "fetch_error" in docs[1].metadata

    def test_fetch_pagination(self, mock_service) -> None:
        """Test fetching more than 10 results (requires pagination)."""
        # Mock response for first page (10 results)
        first_page = {
            "items": [
                {
                    "title": f"Result {i}",
                    "link": f"https://example.com/{i}",
                    "snippet": f"Snippet {i}",
                }
                for i in range(1, 11)
            ],
            "searchInformation": {"totalResults": "50"},
        }

        # Mock response for second page (5 more results)
        second_page = {
            "items": [
                {
                    "title": f"Result {i}",
                    "link": f"https://example.com/{i}",
                    "snippet": f"Snippet {i}",
                }
                for i in range(11, 16)
            ],
            "searchInformation": {"totalResults": "50"},
        }

        mock_cse = mock_service.cse.return_value
        mock_list = mock_cse.list.return_value
        mock_list.execute.side_effect = [first_page, second_page]

        connector = GoogleSearchConnector(
            api_key="test-api-key",
            search_engine_id="test-engine-id",
        )

        results = connector.search("test", max_results=15)

        assert len(results) == 15
        assert results[0].position == 1
        assert results[14].position == 15

    def test_fetch_respects_max_results_setting(self, mock_service) -> None:
        """Test that fetch respects GOOGLE_MAX_RESULTS setting."""
        # Create mock settings that returns google_max_results=2
        with patch("connectors.google_search.get_settings") as mock_settings:
            mock_settings_obj = MagicMock()
            mock_settings_obj.google_api_key = "test-api-key"
            mock_settings_obj.google_search_engine_id = "test-engine-id"
            mock_settings_obj.google_fetch_full_content = False
            mock_settings_obj.google_max_results = 2
            mock_settings.return_value = mock_settings_obj

            connector = GoogleSearchConnector(
                api_key="test-api-key",
                search_engine_id="test-engine-id",
            )

            docs = connector.fetch("test", max_results=100)

            # Should be capped at 2 per settings
            assert len(docs) == 2

    def test_search_result_dataclass(self) -> None:
        """Test SearchResult dataclass."""
        result = SearchResult(
            title="Test Title",
            url="https://example.com",
            snippet="Test snippet",
            position=1,
        )

        assert result.title == "Test Title"
        assert result.url == "https://example.com"
        assert result.snippet == "Test snippet"
        assert result.position == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
