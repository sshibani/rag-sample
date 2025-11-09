"""Web ingestion API endpoints."""

from __future__ import annotations

from time import perf_counter
from typing import List

from fastapi import APIRouter, HTTPException, status

from api.schemas import (
    GoogleSearchIngestRequest,
    URLIngestRequest,
    WebIngestResponse,
    WebIngestResult,
    WikipediaIngestRequest,
)
from connectors.base import ConnectorAuthError, ConnectorError
from connectors.google_search import GoogleSearchConnector
from connectors.web_extractor import WebExtractor
from connectors.wikipedia import WikipediaConnector
from data.loaders import Document
from pipeline.ingest_pipeline import run_ingest_pipeline
from utils.logging import get_logger

LOGGER = get_logger("web_ingest_api")

router = APIRouter(prefix="/ingest", tags=["web-ingest"])


@router.post("/wikipedia", response_model=WebIngestResponse)
async def ingest_wikipedia(request: WikipediaIngestRequest) -> WebIngestResponse:
    """
    Ingest Wikipedia articles.

    Fetches article content from Wikipedia API and ingests into vector database.
    Supports multiple titles in a single request.
    """
    LOGGER.info("Ingesting %d Wikipedia article(s) (language=%s)", len(request.titles), request.language)

    started = perf_counter()
    results: List[WebIngestResult] = []
    all_documents = []
    total_chunks = 0
    vector_dim = 0
    collection = ""

    try:
        # Initialize connector
        connector = WikipediaConnector(
            language=request.language,
            use_cache=request.use_cache,
        )

        # Fetch all articles
        for title in request.titles:
            try:
                LOGGER.info("Fetching Wikipedia article: %s", title)
                document = connector.fetch(title)
                all_documents.append(document)
            except ConnectorError as exc:
                LOGGER.warning("Failed to fetch Wikipedia article '%s': %s", title, exc)
                results.append(
                    WebIngestResult(
                        source=title,
                        sourceType="wikipedia",
                        chunksAdded=0,
                        error=str(exc),
                    )
                )

        # Ingest all successfully fetched documents
        if all_documents:
            summary = run_ingest_pipeline(
                paths=None,
                documents=all_documents,
                embedding_provider=request.embedding_provider,
                chunk_size=request.chunk_size,
                chunk_overlap=request.chunk_overlap,
            )

            total_chunks = summary.added
            vector_dim = summary.vector_dim
            collection = summary.collection

            # Add success results (distribute chunks across documents)
            chunks_per_doc = summary.per_doc_counts
            for doc in all_documents:
                doc_id = doc.id
                chunks = chunks_per_doc.get(doc_id, 0)
                results.append(
                    WebIngestResult(
                        source=doc.metadata.get("file_name", "unknown"),
                        sourceType="wikipedia",
                        chunksAdded=chunks,
                        error=None,
                    )
                )

        duration_ms = int((perf_counter() - started) * 1000)

        return WebIngestResponse(
            results=results,
            totalChunks=total_chunks,
            vectorDim=vector_dim,
            collection=collection,
            durationMs=duration_ms,
        )

    except HTTPException:
        raise
    except Exception as exc:
        LOGGER.exception("Failed to ingest Wikipedia articles")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal error: {str(exc)}",
        ) from exc


@router.post("/google-search", response_model=WebIngestResponse)
async def ingest_google_search(request: GoogleSearchIngestRequest) -> WebIngestResponse:
    """
    Ingest Google Search results.

    Executes search query and ingests top results into vector database.
    """
    LOGGER.info("Ingesting Google Search results: query=%s, max_results=%d", request.query, request.max_results)

    started = perf_counter()
    results: List[WebIngestResult] = []

    try:
        # Initialize connector
        try:
            connector = GoogleSearchConnector(
                fetch_full_content=request.fetch_full_content,
            )
        except ConnectorAuthError as exc:
            LOGGER.error("Google Search authentication failed: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Google Search authentication failed: {str(exc)}",
            ) from exc

        # Execute search and fetch documents
        try:
            documents = connector.fetch(request.query, max_results=request.max_results)
        except ConnectorError as exc:
            LOGGER.error("Failed to execute Google Search: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Search failed: {str(exc)}",
            ) from exc

        if not documents:
            LOGGER.warning("No search results found for: %s", request.query)
            duration_ms = int((perf_counter() - started) * 1000)
            return WebIngestResponse(
                results=[],
                totalChunks=0,
                vectorDim=0,
                collection="",
                durationMs=duration_ms,
            )

        # Ingest documents
        summary = run_ingest_pipeline(
            paths=None,
            documents=documents,
            embedding_provider=request.embedding_provider,
            chunk_size=request.chunk_size,
            chunk_overlap=request.chunk_overlap,
        )

        # Build results list
        for doc in documents:
            url = doc.metadata.get("source_url", "unknown")
            chunks = summary.per_doc_counts.get(doc.id, 0)

            results.append(
                WebIngestResult(
                    source=url,
                    sourceType="google_search",
                    chunksAdded=chunks,
                    error=None,
                )
            )

        duration_ms = int((perf_counter() - started) * 1000)

        return WebIngestResponse(
            results=results,
            totalChunks=summary.added,
            vectorDim=summary.vector_dim,
            collection=summary.collection,
            durationMs=duration_ms,
        )

    except HTTPException:
        raise
    except Exception as exc:
        LOGGER.exception("Failed to ingest Google Search results")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Internal error: {str(exc)}",
        ) from exc


@router.post("/url", response_model=WebIngestResponse)
async def ingest_urls(request: URLIngestRequest) -> WebIngestResponse:
    """
    Ingest content from URLs.

    Fetches and extracts content from provided URLs and ingests into vector database.
    """
    LOGGER.info("Ingesting %d URLs", len(request.urls))

    started = perf_counter()
    results: List[WebIngestResult] = []
    documents: List[Document] = []

    # Initialize extractor
    extractor = WebExtractor(use_cache=request.use_cache)

    # Fetch content from each URL
    for url in request.urls:
        try:
            LOGGER.debug("Fetching URL: %s", url)
            document = extractor.fetch(url)
            documents.append(document)

            results.append(
                WebIngestResult(
                    source=url,
                    sourceType="web",
                    chunksAdded=0,  # Will be updated after ingestion
                    error=None,
                )
            )

        except ConnectorError as exc:
            LOGGER.warning("Failed to fetch URL %s: %s", url, exc)
            results.append(
                WebIngestResult(
                    source=url,
                    sourceType="web",
                    chunksAdded=0,
                    error=str(exc),
                )
            )

    if not documents:
        LOGGER.warning("No documents were successfully fetched")
        duration_ms = int((perf_counter() - started) * 1000)
        return WebIngestResponse(
            results=results,
            totalChunks=0,
            vectorDim=0,
            collection="",
            durationMs=duration_ms,
        )

    try:
        # Ingest documents
        summary = run_ingest_pipeline(
            paths=None,
            documents=documents,
            embedding_provider=request.embedding_provider,
            chunk_size=request.chunk_size,
            chunk_overlap=request.chunk_overlap,
        )

        # Update chunk counts in results
        for result, doc in zip(results, documents):
            if result.error is None:
                result.chunksAdded = summary.per_doc_counts.get(doc.id, 0)

        duration_ms = int((perf_counter() - started) * 1000)

        return WebIngestResponse(
            results=results,
            totalChunks=summary.added,
            vectorDim=summary.vector_dim,
            collection=summary.collection,
            durationMs=duration_ms,
        )

    except Exception as exc:
        LOGGER.exception("Failed to ingest URLs")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Ingestion failed: {str(exc)}",
        ) from exc


@router.delete("/cache/{source_type}/{source_id}")
async def invalidate_cache(source_type: str, source_id: str) -> dict:
    """
    Invalidate cached content.

    Args:
        source_type: Type of source (wikipedia, web, google_search)
        source_id: Source identifier

    Returns:
        Status message
    """
    from connectors.cache import CacheManager

    LOGGER.info("Invalidating cache: %s:%s", source_type, source_id)

    try:
        cache = CacheManager()
        deleted = cache.invalidate(source_type, source_id)

        if deleted:
            return {"status": "success", "message": f"Cache entry deleted: {source_type}:{source_id}"}
        else:
            return {"status": "not_found", "message": f"No cache entry found: {source_type}:{source_id}"}

    except Exception as exc:
        LOGGER.exception("Failed to invalidate cache")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Cache invalidation failed: {str(exc)}",
        ) from exc


__all__ = ["router"]
