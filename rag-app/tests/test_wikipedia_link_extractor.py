"""Tests for Wikipedia link extraction."""

from __future__ import annotations

import pytest

from connectors.wikipedia.link_extractor import WikipediaLinkExtractor


def test_extract_links_from_sample_html():
    """Test extracting links from sample HTML."""
    html = """
    <html>
        <div id="mw-content-text">
            <p>This is about <a href="/wiki/Machine_Learning">Machine Learning</a>.</p>
            <p>Related to <a href="/wiki/Deep_Learning">Deep Learning</a>.</p>
            <p>See also <a href="/wiki/Neural_Network">Neural Network</a>.</p>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=10, strategy="first")
    links = extractor.extract_links(html, "Test Page")

    assert len(links) == 3
    assert "Machine Learning" in links
    assert "Deep Learning" in links
    assert "Neural Network" in links


def test_exclude_patterns():
    """Test that exclude patterns are filtered out."""
    html = """
    <html>
        <div id="mw-content-text">
            <p><a href="/wiki/Machine_Learning">Machine Learning</a></p>
            <p><a href="/wiki/List_of_algorithms">List of algorithms</a></p>
            <p><a href="/wiki/Category:AI">Category:AI</a></p>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=10)
    links = extractor.extract_links(html, "Test Page")

    assert "Machine Learning" in links
    assert "List of algorithms" not in links  # Excluded by "List of" pattern
    assert not any("Category:" in link for link in links)


def test_max_links_limit():
    """Test that max_links is enforced."""
    html = """
    <html>
        <div id="mw-content-text">
            <p><a href="/wiki/Link_1">Link 1</a></p>
            <p><a href="/wiki/Link_2">Link 2</a></p>
            <p><a href="/wiki/Link_3">Link 3</a></p>
            <p><a href="/wiki/Link_4">Link 4</a></p>
            <p><a href="/wiki/Link_5">Link 5</a></p>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=3, strategy="first")
    links = extractor.extract_links(html, "Test Page")

    assert len(links) == 3
    assert links == ["Link 1", "Link 2", "Link 3"]


def test_duplicate_links_removed():
    """Test that duplicate links are removed."""
    html = """
    <html>
        <div id="mw-content-text">
            <p><a href="/wiki/Machine_Learning">Machine Learning</a></p>
            <p><a href="/wiki/Machine_Learning">Machine Learning</a></p>
            <p><a href="/wiki/Deep_Learning">Deep Learning</a></p>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=10)
    links = extractor.extract_links(html, "Test Page")

    assert len(links) == 2
    assert "Machine Learning" in links
    assert "Deep Learning" in links


def test_exclude_self_links():
    """Test that links to the same page are excluded."""
    html = """
    <html>
        <div id="mw-content-text">
            <p><a href="/wiki/Current_Page">Current Page</a></p>
            <p><a href="/wiki/Other_Page">Other Page</a></p>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=10)
    links = extractor.extract_links(html, "Current Page")

    assert len(links) == 1
    assert "Other Page" in links
    assert "Current Page" not in links


def test_decode_url_encoded_titles():
    """Test that URL-encoded titles are decoded correctly."""
    html = """
    <html>
        <div id="mw-content-text">
            <p><a href="/wiki/Python_%28programming_language%29">Python</a></p>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=10)
    links = extractor.extract_links(html, "Test Page")

    assert len(links) == 1
    assert "Python (programming language)" in links


def test_skip_anchors():
    """Test that section anchors are stripped."""
    html = """
    <html>
        <div id="mw-content-text">
            <p><a href="/wiki/Machine_Learning#History">Machine Learning</a></p>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=10)
    links = extractor.extract_links(html, "Test Page")

    assert len(links) == 1
    assert "Machine Learning" in links


def test_skip_external_links():
    """Test that external links are skipped."""
    html = """
    <html>
        <div id="mw-content-text">
            <p><a href="/wiki/Machine_Learning">Machine Learning</a></p>
            <p><a href="https://example.com">External Link</a></p>
            <p><a href="/w/index.php?title=Special:Search">Search</a></p>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=10)
    links = extractor.extract_links(html, "Test Page")

    assert len(links) == 1
    assert "Machine Learning" in links


def test_remove_unwanted_elements():
    """Test that links in infoboxes and navboxes are excluded."""
    html = """
    <html>
        <div id="mw-content-text">
            <p><a href="/wiki/Main_Article">Main Article</a></p>
            <table class="infobox">
                <a href="/wiki/Infobox_Link">Infobox Link</a>
            </table>
            <div class="navbox">
                <a href="/wiki/Navbox_Link">Navbox Link</a>
            </div>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=10)
    links = extractor.extract_links(html, "Test Page")

    # Only the main article link should be extracted
    assert len(links) == 1
    assert "Main Article" in links
    assert "Infobox Link" not in links
    assert "Navbox Link" not in links


def test_no_main_content():
    """Test handling of HTML without main content."""
    html = """
    <html>
        <p><a href="/wiki/Some_Link">Some Link</a></p>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=10)
    links = extractor.extract_links(html, "Test Page")

    assert len(links) == 0


def test_random_strategy():
    """Test random link selection strategy."""
    html = """
    <html>
        <div id="mw-content-text">
            <p><a href="/wiki/Link_1">Link 1</a></p>
            <p><a href="/wiki/Link_2">Link 2</a></p>
            <p><a href="/wiki/Link_3">Link 3</a></p>
            <p><a href="/wiki/Link_4">Link 4</a></p>
            <p><a href="/wiki/Link_5">Link 5</a></p>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(max_links=3, strategy="random")
    links = extractor.extract_links(html, "Test Page")

    # Should return exactly 3 links
    assert len(links) == 3
    # All returned links should be from the original set
    all_possible = ["Link 1", "Link 2", "Link 3", "Link 4", "Link 5"]
    for link in links:
        assert link in all_possible


def test_custom_exclude_patterns():
    """Test custom exclude patterns."""
    html = """
    <html>
        <div id="mw-content-text">
            <p><a href="/wiki/Good_Article">Good Article</a></p>
            <p><a href="/wiki/Timeline_of_events">Timeline of events</a></p>
            <p><a href="/wiki/Index_of_topics">Index of topics</a></p>
        </div>
    </html>
    """

    extractor = WikipediaLinkExtractor(
        max_links=10, exclude_patterns=["Timeline", "Index"]
    )
    links = extractor.extract_links(html, "Test Page")

    assert len(links) == 1
    assert "Good Article" in links
    assert "Timeline of events" not in links
    assert "Index of topics" not in links
