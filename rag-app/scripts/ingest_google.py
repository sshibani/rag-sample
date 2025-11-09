"""CLI script for ingesting Google Search results."""

import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

import argparse

from connectors.base import ConnectorAuthError, ConnectorError
from connectors.google_search import GoogleSearchConnector
from pipeline.ingest_pipeline import run_ingest_pipeline
from utils.logging import get_logger

LOGGER = get_logger("ingest_google")


def main():
    parser = argparse.ArgumentParser(description="Ingest Google Search results into RAG vector database")
    parser.add_argument("query", help="Search query")
    parser.add_argument(
        "--max-results",
        "-n",
        type=int,
        default=10,
        help="Maximum number of results to ingest (default: 10)",
    )
    parser.add_argument(
        "--full-content",
        "-f",
        action="store_true",
        help="Fetch full page content instead of snippets",
    )
    parser.add_argument(
        "--embedding-provider",
        "-e",
        default=None,
        help="Embedding provider override (default: from settings)",
    )
    parser.add_argument("--chunk-size", "-c", type=int, default=None, help="Chunk size override")
    parser.add_argument("--chunk-overlap", "-o", type=int, default=None, help="Chunk overlap override")

    args = parser.parse_args()

    # Initialize connector
    try:
        connector = GoogleSearchConnector(
            fetch_full_content=args.full_content,
        )
    except ConnectorAuthError as exc:
        LOGGER.error("Authentication failed: %s", exc)
        LOGGER.error("Please set GOOGLE_API_KEY and GOOGLE_SEARCH_ENGINE_ID in .env")
        sys.exit(1)

    LOGGER.info("Searching Google: %s (max_results=%d)", args.query, args.max_results)

    # Execute search and fetch documents
    try:
        documents = connector.fetch(args.query, max_results=args.max_results)
    except ConnectorError as exc:
        LOGGER.error("Search failed: %s", exc)
        sys.exit(1)

    if not documents:
        LOGGER.warning("No search results found")
        sys.exit(0)

    LOGGER.info("Found %d search results", len(documents))

    # Ingest documents
    try:
        LOGGER.info("Ingesting search results into vector database...")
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

        # Show per-document stats
        for doc_id, count in summary.per_doc_counts.items():
            LOGGER.info("  - %s: %d chunks", doc_id, count)

    except Exception as exc:
        LOGGER.exception("Ingestion failed: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
