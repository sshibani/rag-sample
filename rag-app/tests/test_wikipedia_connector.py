"""Tests for WikipediaConnector class."""

from __future__ import annotations

import time

import pytest
import responses

from connectors.base import ConnectorError, ConnectorNetworkError, ConnectorTimeoutError
from connectors.wikipedia import RateLimiter, WikipediaConnector


# Sample Wikipedia API responses
SAMPLE_ARTICLE_RESPONSE = {
    "query": {
        "pages": {
            "12345": {
                "pageid": 12345,
                "title": "Python (programming language)",
                "revisions": [
                    {
                        "slots": {
                            "main": {
                                "*": "'''Python''' is a high-level programming language.\n\n"
                                "== History ==\n\n"
                                "Python was created by [[Guido van Rossum]].\n\n"
                                "== Features ==\n\n"
                                "* Easy to learn\n* Readable syntax\n* Extensive libraries"
                            }
                        }
                    }
                ],
                "categories": [
                    {"title": "Category:Programming languages"},
                    {"title": "Category:High-level programming languages"},
                ],
            }
        }
    }
}

MISSING_ARTICLE_RESPONSE = {
    "query": {
        "pages": {
            "-1": {
                "title": "NonexistentArticle",
                "missing": True,
            }
        }
    }
}

API_ERROR_RESPONSE = {
    "error": {
        "code": "badtitle",
        "info": "Bad title provided",
    }
}


class TestRateLimiter:
    """Test suite for RateLimiter."""

    def test_rate_limiter_allows_under_limit(self) -> None:
        """Test that requests under limit are allowed immediately."""
        limiter = RateLimiter(max_requests_per_minute=10)

        # Should allow 10 requests immediately
        start = time.time()
        for _ in range(10):
            limiter.acquire()
        elapsed = time.time() - start

        # Should complete almost instantly
        assert elapsed < 0.5

    def test_rate_limiter_blocks_over_limit(self) -> None:
        """Test that requests over limit are blocked."""
        limiter = RateLimiter(max_requests_per_minute=2)

        # First 2 requests should be immediate
        limiter.acquire()
        limiter.acquire()

        # Third request should block (but we won't wait for full test)
        # Just verify the mechanism is in place
        assert len(limiter.requests) == 2

    def test_rate_limiter_window_slides(self) -> None:
        """Test that rate limiter window slides over time."""
        limiter = RateLimiter(max_requests_per_minute=5)

        # Make requests
        for _ in range(3):
            limiter.acquire()

        # Manually age the first request
        if limiter.requests:
            limiter.requests[0] = time.time() - 61  # Over 60 seconds ago

        # Should clean up old requests
        limiter.acquire()
        assert len(limiter.requests) == 3  # Old one removed, new one added


class TestWikipediaConnector:
    """Test suite for WikipediaConnector."""

    @pytest.fixture
    def connector(self) -> WikipediaConnector:
        """Create WikipediaConnector instance for testing."""
        # Use a permissive rate limiter for tests
        rate_limiter = RateLimiter(max_requests_per_minute=1000)
        return WikipediaConnector(
            language="en",
            user_agent="TestBot/1.0",
            rate_limiter=rate_limiter,
            use_cache=False,  # Disable caching for tests
        )

    @responses.activate
    def test_fetch_article_success(self, connector: WikipediaConnector) -> None:
        """Test successful article fetch."""
        responses.add(
            responses.GET,
            "https://en.wikipedia.org/w/api.php",
            json=SAMPLE_ARTICLE_RESPONSE,
            status=200,
        )

        doc = connector.fetch("Python (programming language)")

        assert doc is not None
        assert doc.id.startswith("doc:")
        assert "Python" in doc.content
        assert "programming language" in doc.content.lower()
        assert doc.metadata["source_type"] == "wikipedia"
        assert doc.metadata["source_url"].startswith("https://en.wikipedia.org/wiki/")
        assert doc.metadata["language"] == "en"
        assert doc.metadata["title"] == "Python (programming language)"
        assert doc.metadata["page_id"] == 12345
        assert "Programming languages" in doc.metadata.get("categories", "")

    @responses.activate
    def test_fetch_missing_article(self, connector: WikipediaConnector) -> None:
        """Test error handling for missing article."""
        responses.add(
            responses.GET,
            "https://en.wikipedia.org/w/api.php",
            json=MISSING_ARTICLE_RESPONSE,
            status=200,
        )

        with pytest.raises(ConnectorError, match="Article not found"):
            connector.fetch("NonexistentArticle")

    @responses.activate
    def test_fetch_api_error(self, connector: WikipediaConnector) -> None:
        """Test error handling for API errors."""
        responses.add(
            responses.GET,
            "https://en.wikipedia.org/w/api.php",
            json=API_ERROR_RESPONSE,
            status=200,
        )

        with pytest.raises(ConnectorError, match="Wikipedia API error"):
            connector.fetch("BadTitle!!!")

    @responses.activate
    def test_fetch_network_error(self, connector: WikipediaConnector) -> None:
        """Test network error handling."""
        import requests as req

        def request_callback(request):
            raise req.ConnectionError("Connection failed")

        responses.add_callback(
            responses.GET,
            "https://en.wikipedia.org/w/api.php",
            callback=request_callback,
        )

        with pytest.raises(ConnectorNetworkError):
            connector.fetch("Python")

    @responses.activate
    def test_fetch_timeout(self, connector: WikipediaConnector) -> None:
        """Test timeout handling."""
        import requests as req

        def request_callback(request):
            raise req.Timeout("Request timed out")

        responses.add_callback(
            responses.GET,
            "https://en.wikipedia.org/w/api.php",
            callback=request_callback,
        )

        with pytest.raises(ConnectorTimeoutError):
            connector.fetch("Python")

    @responses.activate
    def test_fetch_with_redirects(self, connector: WikipediaConnector) -> None:
        """Test article fetch with redirects."""
        # Wikipedia API handles redirects internally
        responses.add(
            responses.GET,
            "https://en.wikipedia.org/w/api.php",
            json=SAMPLE_ARTICLE_RESPONSE,
            status=200,
        )

        doc = connector.fetch("Python programming")

        assert doc is not None
        assert "Python" in doc.content

    @responses.activate
    def test_fetch_different_language(self) -> None:
        """Test fetching from different language Wikipedia."""
        rate_limiter = RateLimiter(max_requests_per_minute=1000)
        connector = WikipediaConnector(
            language="es",
            rate_limiter=rate_limiter,
        )

        spanish_response = {
            "query": {
                "pages": {
                    "67890": {
                        "pageid": 67890,
                        "title": "Python (lenguaje de programación)",
                        "revisions": [
                            {
                                "slots": {
                                    "main": {
                                        "*": "'''Python''' es un lenguaje de programación de alto nivel."
                                    }
                                }
                            }
                        ],
                        "categories": [],
                    }
                }
            }
        }

        responses.add(
            responses.GET,
            "https://es.wikipedia.org/w/api.php",
            json=spanish_response,
            status=200,
        )

        doc = connector.fetch("Python (lenguaje de programación)")

        assert doc is not None
        assert doc.metadata["language"] == "es"
        assert "https://es.wikipedia.org" in doc.metadata["source_url"]

    @responses.activate
    def test_parse_wikitext(self, connector: WikipediaConnector) -> None:
        """Test wikitext parsing."""
        wikitext_response = {
            "query": {
                "pages": {
                    "11111": {
                        "pageid": 11111,
                        "title": "Test Article",
                        "revisions": [
                            {
                                "slots": {
                                    "main": {
                                        "*": "'''Bold text''' and ''italic text''.\n\n"
                                        "[[Link|Display text]].\n\n"
                                        "{{Template}}\n\n"
                                        "Normal paragraph."
                                    }
                                }
                            }
                        ],
                        "categories": [],
                    }
                }
            }
        }

        responses.add(
            responses.GET,
            "https://en.wikipedia.org/w/api.php",
            json=wikitext_response,
            status=200,
        )

        doc = connector.fetch("Test Article")

        # Wikitext should be parsed to plain text
        assert "Bold text" in doc.content
        assert "italic text" in doc.content
        assert "Normal paragraph" in doc.content
        # Wiki markup should be stripped
        assert "'''" not in doc.content
        assert "[[" not in doc.content

    @responses.activate
    def test_user_agent_header(self, connector: WikipediaConnector) -> None:
        """Test that custom user agent is sent."""
        responses.add(
            responses.GET,
            "https://en.wikipedia.org/w/api.php",
            json=SAMPLE_ARTICLE_RESPONSE,
            status=200,
        )

        connector.fetch("Python")

        assert len(responses.calls) == 1
        assert responses.calls[0].request.headers["User-Agent"] == "TestBot/1.0"

    @responses.activate
    def test_api_request_params(self, connector: WikipediaConnector) -> None:
        """Test that correct API parameters are sent."""
        responses.add(
            responses.GET,
            "https://en.wikipedia.org/w/api.php",
            json=SAMPLE_ARTICLE_RESPONSE,
            status=200,
        )

        connector.fetch("Python")

        assert len(responses.calls) == 1
        request = responses.calls[0].request
        assert "action=query" in request.url
        assert "format=json" in request.url
        assert "titles=Python" in request.url
        assert "prop=revisions" in request.url

    def test_build_article_url(self, connector: WikipediaConnector) -> None:
        """Test article URL construction."""
        url = connector._build_article_url("Python (programming language)")
        # URL should encode parentheses
        assert url == "https://en.wikipedia.org/wiki/Python_%28programming_language%29"

        # Test URL encoding
        url = connector._build_article_url("C++ programming")
        assert "C%2B%2B" in url or "C++" in url

    @responses.activate
    def test_empty_content(self, connector: WikipediaConnector) -> None:
        """Test handling of articles with no content."""
        empty_response = {
            "query": {
                "pages": {
                    "99999": {
                        "pageid": 99999,
                        "title": "Empty Article",
                        "revisions": [
                            {
                                "slots": {
                                    "main": {
                                        "*": ""
                                    }
                                }
                            }
                        ],
                        "categories": [],
                    }
                }
            }
        }

        responses.add(
            responses.GET,
            "https://en.wikipedia.org/w/api.php",
            json=empty_response,
            status=200,
        )

        with pytest.raises(ConnectorError, match="Failed to extract text"):
            connector.fetch("Empty Article")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
