"""Wikipedia link extraction for recursive crawling."""

from __future__ import annotations

import random
import urllib.parse
from typing import List, Literal

from bs4 import BeautifulSoup

from utils.logging import get_logger

LOGGER = get_logger("wikipedia_link_extractor")


class WikipediaLinkExtractor:
    """Extract internal Wikipedia links from page HTML."""

    def __init__(
        self,
        max_links: int = 10,
        strategy: Literal["first", "random", "relevance"] = "first",
        exclude_patterns: List[str] | None = None,
    ):
        """
        Initialize link extractor.

        Args:
            max_links: Maximum number of links to extract
            strategy: Link selection strategy (first, random, relevance)
            exclude_patterns: Page title patterns to exclude
        """
        self.max_links = max_links
        self.strategy = strategy
        self.exclude_patterns = exclude_patterns or [
            "List of",
            "Category:",
            "Template:",
            "Wikipedia:",
            "Help:",
            "Portal:",
            "File:",
            "Special:",
        ]

    def extract_links(self, page_html: str, page_title: str) -> List[str]:
        """
        Extract Wikipedia internal links from page HTML.

        Args:
            page_html: Raw HTML content of Wikipedia page
            page_title: Current page title (for logging)

        Returns:
            List of Wikipedia page titles (not URLs)
        """
        try:
            soup = BeautifulSoup(page_html, "lxml")

            # Find main content area (exclude navigation, footer, infoboxes)
            main_content = soup.find("div", {"id": "mw-content-text"})
            if not main_content:
                LOGGER.warning("No main content found in %s", page_title)
                return []

            # Remove unwanted elements
            for unwanted in main_content.find_all(
                ["table", "div"],
                class_=["infobox", "navbox", "sidebar", "vertical-navbox", "toc"],
            ):
                unwanted.decompose()

            # Extract all internal Wikipedia links
            all_links = []
            for link in main_content.find_all("a", href=True):
                href = link["href"]

                # Filter: internal Wikipedia links only
                if not href.startswith("/wiki/"):
                    continue

                # Extract page title from URL
                link_title = href.replace("/wiki/", "")
                link_title = urllib.parse.unquote(link_title)
                link_title = link_title.replace("_", " ")

                # Skip anchors (links to sections on same page)
                if "#" in link_title:
                    link_title = link_title.split("#")[0]

                # Skip if empty after processing
                if not link_title:
                    continue

                # Skip special pages (File:, Category:, etc.)
                if ":" in link_title:
                    continue

                # Skip excluded patterns
                if any(pattern in link_title for pattern in self.exclude_patterns):
                    continue

                all_links.append(link_title)

            # Remove duplicates while preserving order
            seen = set()
            unique_links = []
            for link in all_links:
                if link not in seen and link != page_title:
                    seen.add(link)
                    unique_links.append(link)

            # Apply selection strategy
            selected_links = self._select_links(unique_links)

            LOGGER.info("Extracted %d links from %s", len(selected_links), page_title)
            return selected_links

        except Exception as e:
            LOGGER.error("Failed to extract links from %s: %s", page_title, e)
            return []

    def _select_links(self, links: List[str]) -> List[str]:
        """Select links based on strategy."""
        if len(links) <= self.max_links:
            return links

        if self.strategy == "first":
            return links[: self.max_links]
        elif self.strategy == "random":
            return random.sample(links, self.max_links)
        elif self.strategy == "relevance":
            # Simple relevance: earlier links are more relevant
            # (Already ordered by position in HTML)
            return links[: self.max_links]
        else:
            return links[: self.max_links]


__all__ = ["WikipediaLinkExtractor"]
