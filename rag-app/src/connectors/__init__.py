"""Web content connectors for RAG ingestion."""

from connectors.base import Connector
from connectors.cache import CacheManager
from connectors.web_extractor import WebExtractor
from connectors.wikipedia import RateLimiter, WikipediaConnector

# Lazy import for GoogleSearchConnector to avoid cryptography dependency issues
# Import only when needed
def __getattr__(name):
    if name == "GoogleSearchConnector":
        from connectors.google_search import GoogleSearchConnector
        return GoogleSearchConnector
    elif name == "SearchResult":
        from connectors.google_search import SearchResult
        return SearchResult
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")

__all__ = [
    "Connector",
    "WebExtractor",
    "WikipediaConnector",
    "RateLimiter",
    "GoogleSearchConnector",
    "SearchResult",
    "CacheManager",
]
