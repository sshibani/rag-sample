"""CLI script for ingesting Wikipedia articles."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import argparse

from connectors.base import ConnectorError
from connectors.wikipedia import WikipediaConnector
from pipeline.ingest_pipeline import run_ingest_pipeline
from utils.logging import get_logger

LOGGER = get_logger("ingest_wikipedia")


def main():
    parser = argparse.ArgumentParser(description="Ingest Wikipedia articles into RAG vector database")
    parser.add_argument("titles", nargs="+", help="Wikipedia article titles to ingest")
    parser.add_argument("--language", "-l", default="en", help="Wikipedia language code (default: en)")
    parser.add_argument(
        "--embedding-provider",
        "-e",
        default=None,
        help="Embedding provider override (default: from settings)",
    )
    parser.add_argument("--chunk-size", "-c", type=int, default=None, help="Chunk size override")
    parser.add_argument("--chunk-overlap", "-o", type=int, default=None, help="Chunk overlap override")
    parser.add_argument("--no-cache", action="store_true", help="Disable caching")

    args = parser.parse_args()

    # Initialize connector
    connector = WikipediaConnector(
        language=args.language,
        use_cache=not args.no_cache,
    )

    LOGGER.info("Fetching %d Wikipedia articles (language=%s)", len(args.titles), args.language)

    # Fetch articles
    documents = []
    failed_titles = []

    for title in args.titles:
        try:
            LOGGER.info("Fetching article: %s", title)
            doc = connector.fetch(title)
            documents.append(doc)
            LOGGER.info("✓ Fetched: %s (%d chars)", title, len(doc.content))
        except ConnectorError as exc:
            LOGGER.error("✗ Failed to fetch %s: %s", title, exc)
            failed_titles.append(title)

    if not documents:
        LOGGER.error("No articles were successfully fetched")
        sys.exit(1)

    LOGGER.info("Successfully fetched %d/%d articles", len(documents), len(args.titles))

    # Ingest documents
    try:
        LOGGER.info("Ingesting articles into vector database...")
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

        if failed_titles:
            LOGGER.warning("Failed titles: %s", ", ".join(failed_titles))
            sys.exit(2)  # Partial success

    except Exception as exc:
        LOGGER.exception("Ingestion failed: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
