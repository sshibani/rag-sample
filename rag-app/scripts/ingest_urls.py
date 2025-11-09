"""CLI script for ingesting content from URLs."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import argparse

from connectors.base import ConnectorError
from connectors.web_extractor import WebExtractor
from pipeline.ingest_pipeline import run_ingest_pipeline
from utils.logging import get_logger

LOGGER = get_logger("ingest_urls")


def main():
    parser = argparse.ArgumentParser(description="Ingest content from URLs into RAG vector database")
    parser.add_argument("urls", nargs="+", help="URLs to ingest")
    parser.add_argument(
        "--embedding-provider",
        "-e",
        default=None,
        help="Embedding provider override (default: from settings)",
    )
    parser.add_argument("--chunk-size", "-c", type=int, default=None, help="Chunk size override")
    parser.add_argument("--chunk-overlap", "-o", type=int, default=None, help="Chunk overlap override")
    parser.add_argument("--no-cache", action="store_true", help="Disable caching")
    parser.add_argument("--ignore-robots", action="store_true", help="Ignore robots.txt")

    args = parser.parse_args()

    # Initialize extractor
    extractor = WebExtractor(
        use_cache=not args.no_cache,
        respect_robots_txt=not args.ignore_robots,
    )

    LOGGER.info("Fetching %d URLs", len(args.urls))

    # Fetch content from URLs
    documents = []
    failed_urls = []

    for url in args.urls:
        try:
            LOGGER.info("Fetching: %s", url)
            doc = extractor.fetch(url)
            documents.append(doc)
            LOGGER.info("✓ Fetched: %s (%d chars)", url, len(doc.content))
        except ConnectorError as exc:
            LOGGER.error("✗ Failed to fetch %s: %s", url, exc)
            failed_urls.append(url)

    if not documents:
        LOGGER.error("No URLs were successfully fetched")
        sys.exit(1)

    LOGGER.info("Successfully fetched %d/%d URLs", len(documents), len(args.urls))

    # Ingest documents
    try:
        LOGGER.info("Ingesting content into vector database...")
        summary = run_ingest_pipeline(
            paths=None,
            documents=documents,
            embedding_provider=args.embedding_provider,
            chunk_size=args.chunk_size,
            chunk_overlap=args.chunk_overlap,
        )

        LOGGER.info("✓ Ingestion complete!")
        LOGGER.info("  - Chunks added: %d", summary.added)
        LOGGER.info("  - Vector dimension: %d", summary.vector_dim)
        LOGGER.info("  - Collection: %s", summary.collection)
        LOGGER.info("  - Duration: %.2fs", summary.duration_ms / 1000)

        if failed_urls:
            LOGGER.warning("Failed URLs: %s", ", ".join(failed_urls))
            sys.exit(2)  # Partial success

    except Exception as exc:
        LOGGER.exception("Ingestion failed: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
