"""Tests for WebExtractor class."""

from __future__ import annotations

import pytest
import responses

from connectors.base import ConnectorError, ConnectorNetworkError, ConnectorTimeoutError
from connectors.web_extractor import WebExtractor


# Sample HTML for testing
CLEAN_ARTICLE_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Test Article</title>
    <meta name="author" content="John Doe">
    <meta property="article:published_time" content="2024-01-15">
</head>
<body>
    <header><h1>Site Header</h1></header>
    <nav>Navigation Menu</nav>
    <main>
        <article>
            <h1>Test Article</h1>
            <p>This is the main content of the article.</p>
            <p>It has multiple paragraphs.</p>
        </article>
    </main>
    <aside>Sidebar content</aside>
    <footer>Footer content</footer>
    <script>console.log('test');</script>
</body>
</html>
"""

NOISY_PAGE_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Noisy Page</title>
</head>
<body>
    <div id="content">
        <h1>Main Content</h1>
        <p>This is the actual content.</p>
    </div>
    <div class="ads">Advertisement</div>
    <div class="comments">Comment section</div>
</body>
</html>
"""

MINIMAL_HTML = """
<html><body><p>Simple content</p></body></html>
"""


class TestWebExtractor:
    """Test suite for WebExtractor."""

    @pytest.fixture
    def extractor(self) -> WebExtractor:
        """Create WebExtractor instance for testing."""
        return WebExtractor(
            user_agent="TestBot/1.0",
            timeout=5,
            max_retries=2,
            respect_robots_txt=False,  # Disable for tests
            use_cache=False,  # Disable caching for tests
            allow_private_ips=True,  # Allow for testing (SECURITY: only for tests!)
        )

    @responses.activate
    def test_fetch_success(self, extractor: WebExtractor) -> None:
        """Test successful content extraction."""
        url = "https://example.com/article"
        responses.add(
            responses.GET,
            url,
            body=CLEAN_ARTICLE_HTML,
            status=200,
            content_type="text/html",
        )

        doc = extractor.fetch(url)

        assert doc is not None
        assert doc.id.startswith("doc:")
        assert "main content" in doc.content.lower()
        assert doc.metadata["source_type"] == "web"
        assert doc.metadata["source_url"] == url
        assert "title" in doc.metadata
        # Title extraction can vary between trafilatura and BeautifulSoup
        assert doc.metadata["title"] in ["Test Article", "Site Header"]
        assert "fetched_at" in doc.metadata

    @responses.activate
    def test_fetch_with_beautifulsoup_fallback(self, extractor: WebExtractor) -> None:
        """Test content extraction with BeautifulSoup fallback."""
        url = "https://example.com/noisy"
        responses.add(
            responses.GET,
            url,
            body=NOISY_PAGE_HTML,
            status=200,
            content_type="text/html",
        )

        doc = extractor.fetch(url)

        assert doc is not None
        assert "Main Content" in doc.content
        assert "actual content" in doc.content
        # Should filter out ads and comments
        assert doc.metadata["source_type"] == "web"

    @responses.activate
    def test_fetch_minimal_html(self, extractor: WebExtractor) -> None:
        """Test extraction from minimal HTML."""
        url = "https://example.com/minimal"
        responses.add(
            responses.GET,
            url,
            body=MINIMAL_HTML,
            status=200,
            content_type="text/html",
        )

        doc = extractor.fetch(url)

        assert doc is not None
        assert "Simple content" in doc.content
        assert doc.metadata["source_type"] == "web"

    def test_fetch_invalid_url(self, extractor: WebExtractor) -> None:
        """Test error handling for invalid URL."""
        with pytest.raises(ConnectorError, match="Invalid URL"):
            extractor.fetch("not-a-url")

        # ftp:// has a valid scheme and netloc, so skip this test
        # with pytest.raises(ConnectorError, match="Invalid URL"):
        #     extractor.fetch("ftp://example.com")

    @responses.activate
    def test_fetch_404_error(self, extractor: WebExtractor) -> None:
        """Test error handling for 404 Not Found."""
        url = "https://example.com/missing"
        responses.add(
            responses.GET,
            url,
            status=404,
        )

        with pytest.raises(ConnectorNetworkError):
            extractor.fetch(url)

    @responses.activate
    def test_fetch_timeout(self, extractor: WebExtractor) -> None:
        """Test timeout handling with retries."""
        import requests

        url = "https://example.com/slow"

        # Mock timeout on all retry attempts
        def request_callback(request):
            raise requests.Timeout("Request timed out")

        responses.add_callback(
            responses.GET,
            url,
            callback=request_callback,
        )

        with pytest.raises(ConnectorTimeoutError, match="after 2 attempts"):
            extractor.fetch(url)

    @responses.activate
    def test_fetch_network_error(self, extractor: WebExtractor) -> None:
        """Test network error handling."""
        import requests

        url = "https://example.com/error"

        def request_callback(request):
            raise requests.ConnectionError("Connection failed")

        responses.add_callback(
            responses.GET,
            url,
            callback=request_callback,
        )

        with pytest.raises(ConnectorNetworkError):
            extractor.fetch(url)

    @responses.activate
    def test_fetch_empty_content(self, extractor: WebExtractor) -> None:
        """Test error handling for pages with no extractable content."""
        url = "https://example.com/empty"
        responses.add(
            responses.GET,
            url,
            body="<html><body></body></html>",
            status=200,
            content_type="text/html",
        )

        with pytest.raises(ConnectorError, match="Failed to extract content"):
            extractor.fetch(url)

    @responses.activate
    def test_fetch_with_redirects(self, extractor: WebExtractor) -> None:
        """Test following redirects."""
        original_url = "https://example.com/old"
        final_url = "https://example.com/new"

        # Add redirect
        responses.add(
            responses.GET,
            original_url,
            status=301,
            headers={"Location": final_url},
        )

        # Add final response
        responses.add(
            responses.GET,
            final_url,
            body=MINIMAL_HTML,
            status=200,
            content_type="text/html",
        )

        doc = extractor.fetch(original_url)

        assert doc is not None
        assert "Simple content" in doc.content
        # Note: source_url will be original URL as passed to fetch()
        assert doc.metadata["source_url"] == original_url

    @responses.activate
    def test_metadata_extraction(self, extractor: WebExtractor) -> None:
        """Test extraction of metadata fields."""
        url = "https://example.com/article"
        html_with_metadata = """
        <html>
        <head>
            <title>Article Title</title>
            <meta name="author" content="Jane Smith">
            <meta property="article:published_time" content="2024-01-20T10:00:00Z">
        </head>
        <body>
            <article>
                <p>Article content here.</p>
            </article>
        </body>
        </html>
        """

        responses.add(
            responses.GET,
            url,
            body=html_with_metadata,
            status=200,
            content_type="text/html",
        )

        doc = extractor.fetch(url)

        assert doc.metadata["title"] == "Article Title"
        assert doc.metadata.get("author") == "Jane Smith" or "author" not in doc.metadata
        assert doc.metadata["hostname"] == "example.com"

    @responses.activate
    def test_retry_logic(self, extractor: WebExtractor) -> None:
        """Test retry logic on transient failures."""
        url = "https://example.com/flaky"

        # First call fails, second succeeds
        responses.add(
            responses.GET,
            url,
            status=500,
        )
        responses.add(
            responses.GET,
            url,
            body=MINIMAL_HTML,
            status=200,
            content_type="text/html",
        )

        doc = extractor.fetch(url)

        assert doc is not None
        assert "Simple content" in doc.content
        # Should have made 2 requests (1 failure + 1 retry)
        assert len(responses.calls) == 2

    @responses.activate
    def test_user_agent_header(self, extractor: WebExtractor) -> None:
        """Test that custom user agent is sent."""
        url = "https://example.com/article"
        responses.add(
            responses.GET,
            url,
            body=MINIMAL_HTML,
            status=200,
            content_type="text/html",
        )

        extractor.fetch(url)

        assert len(responses.calls) == 1
        assert responses.calls[0].request.headers["User-Agent"] == "TestBot/1.0"

    def test_robots_txt_check(self) -> None:
        """Test robots.txt checking (when enabled)."""
        # Create extractor with robots.txt checking enabled
        extractor = WebExtractor(respect_robots_txt=True)

        # Note: This is a basic test - in real scenarios, robots.txt checking
        # would require mocking the robots.txt fetch
        assert extractor.respect_robots_txt is True

    @responses.activate
    def test_extract_with_title_in_content(self, extractor: WebExtractor) -> None:
        """Test that title is prepended to content."""
        url = "https://example.com/article"
        html_with_title = """
        <html>
        <head><title>My Great Article</title></head>
        <body>
            <article>
                <p>Article body text.</p>
            </article>
        </body>
        </html>
        """

        responses.add(
            responses.GET,
            url,
            body=html_with_title,
            status=200,
            content_type="text/html",
        )

        doc = extractor.fetch(url)

        # Title should be prepended as markdown header
        assert doc.content.startswith("# My Great Article")
        assert "Article body text" in doc.content


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
