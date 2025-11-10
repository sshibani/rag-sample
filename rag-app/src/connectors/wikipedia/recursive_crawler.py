"""Recursive Wikipedia crawler for knowledge graph building."""

from __future__ import annotations

import asyncio
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set

from connectors.wikipedia.connector import WikipediaConnector
from connectors.wikipedia.link_extractor import WikipediaLinkExtractor
from data.loaders import Document
from utils.logging import get_logger

LOGGER = get_logger("wikipedia_recursive_crawler")


class RecursiveWikipediaCrawler:
    """Recursively crawl and ingest Wikipedia pages."""

    def __init__(
        self,
        connector: WikipediaConnector,
        link_extractor: WikipediaLinkExtractor,
        max_depth: int = 1,
        total_page_limit: int = 50,
        rate_limit_delay_ms: int = 100,
    ):
        """
        Initialize recursive crawler.

        Args:
            connector: Wikipedia connector for fetching pages
            link_extractor: Link extractor for finding related pages
            max_depth: Maximum recursion depth (0-3)
            total_page_limit: Maximum total pages to crawl
            rate_limit_delay_ms: Delay between requests in milliseconds
        """
        self.connector = connector
        self.link_extractor = link_extractor
        self.max_depth = max_depth
        self.total_page_limit = total_page_limit
        self.rate_limit_delay = rate_limit_delay_ms / 1000.0

        # Crawl state
        self.crawl_session_id = str(uuid.uuid4())
        self.visited: Set[str] = set()  # Page titles already processed
        self.documents: List[Document] = []  # All crawled documents
        self.stats = {
            "pages_discovered": 0,
            "pages_ingested": 0,
            "pages_skipped": 0,
            "pages_failed": 0,
            "links_extracted": 0,
            "depth_distribution": defaultdict(int),
        }

    async def crawl(
        self,
        page_title: str,
        current_depth: int = 0,
        link_path: Optional[List[str]] = None,
    ) -> None:
        """
        Recursively crawl Wikipedia pages.

        Args:
            page_title: Wikipedia article title
            current_depth: Current recursion depth
            link_path: Path from root to current page
        """
        if link_path is None:
            link_path = []

        # Check termination conditions
        if current_depth > self.max_depth:
            LOGGER.debug("Max depth reached for %s", page_title)
            return

        if len(self.visited) >= self.total_page_limit:
            LOGGER.info("Total page limit (%d) reached", self.total_page_limit)
            return

        # Normalize page title
        page_title = page_title.strip()

        # Check if already visited
        if page_title in self.visited:
            self.stats["pages_skipped"] += 1
            LOGGER.debug("Skipping already visited page: %s", page_title)
            return

        # Mark as visited
        self.visited.add(page_title)
        self.stats["pages_discovered"] += 1
        link_path = link_path + [page_title]

        try:
            # Fetch Wikipedia page with HTML for link extraction
            LOGGER.info("Fetching page: %s (depth %d)", page_title, current_depth)
            document = self.connector.fetch(page_title, include_html=True)

            # Add crawl metadata
            document.metadata.update(
                {
                    "crawl_session_id": self.crawl_session_id,
                    "crawl_depth": current_depth,
                    "is_root_page": current_depth == 0,
                    "source_page_title": link_path[-2] if len(link_path) > 1 else None,
                    "link_path": ",".join(link_path),
                    "crawl_timestamp": datetime.now(timezone.utc).isoformat(),
                }
            )

            # Store document
            self.documents.append(document)
            self.stats["pages_ingested"] += 1
            self.stats["depth_distribution"][current_depth] += 1

            LOGGER.info("Ingested page: %s (depth %d)", page_title, current_depth)

            # Extract links if not at max depth
            if current_depth < self.max_depth:
                # Get page HTML for link extraction
                page_html = document.metadata.get("page_html", "")

                if page_html:
                    links = self.link_extractor.extract_links(page_html, page_title)
                    self.stats["links_extracted"] += len(links)

                    LOGGER.info("Extracted %d links from %s", len(links), page_title)

                    # Recursively crawl linked pages
                    for link_title in links:
                        # Check page limit before each crawl
                        if len(self.visited) >= self.total_page_limit:
                            LOGGER.info("Page limit reached, stopping crawl")
                            break

                        # Rate limiting
                        await asyncio.sleep(self.rate_limit_delay)

                        # Recursive call
                        await self.crawl(link_title, current_depth + 1, link_path)
                else:
                    LOGGER.warning(
                        "No HTML content available for link extraction: %s",
                        page_title,
                    )

        except Exception as e:
            self.stats["pages_failed"] += 1
            LOGGER.error("Failed to crawl %s: %s", page_title, e, exc_info=True)

    def get_documents(self) -> List[Document]:
        """Return all crawled documents."""
        return self.documents

    def get_stats(self) -> Dict:
        """Return crawl statistics."""
        return {
            "crawl_session_id": self.crawl_session_id,
            "pages_discovered": self.stats["pages_discovered"],
            "pages_ingested": self.stats["pages_ingested"],
            "pages_skipped": self.stats["pages_skipped"],
            "pages_failed": self.stats["pages_failed"],
            "links_extracted": self.stats["links_extracted"],
            "depth_distribution": dict(self.stats["depth_distribution"]),
        }


__all__ = ["RecursiveWikipediaCrawler"]
