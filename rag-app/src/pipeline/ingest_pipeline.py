from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from time import perf_counter
from typing import Dict, List, Sequence

from config.settings import get_settings
from data.chunkers import chunk_documents
from data.loaders import Document, load_documents
from data.preprocess import clean_documents
from embeddings.base import Embeddings
from embeddings.openai_embedder import OpenAIEmbedder
from pipeline.delta import DeltaSummary, compute_delta, should_skip_file
from pipeline.errors import IngestPipelineError
from graph.graph_builder import build_graph_from_chunks
from graph.errors import GraphError
from utils.logging import get_logger
from utils.timing import time_block
from vectorstore.errors import VectorStoreConnectionError, VectorStoreError
from vectorstore.qdrant_store import QdrantVectorStore

LOGGER = get_logger("ingest")


def _instantiate_embeddings(provider: str) -> Embeddings:
    if provider == "openai":
        return OpenAIEmbedder()
    if provider in {"hf", "huggingface"}:
        from embeddings.hf_embedder import HuggingFaceEmbedder

        return HuggingFaceEmbedder()
    raise ValueError(f"Unsupported embedding provider: {provider}")


def _chunk_documents_with_strategy(
    docs: Sequence[Document],
    *,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list:
    """
    Chunk documents using recursive character chunking.

    Args:
        docs: Documents to chunk
        chunk_size: Chunk size override
        chunk_overlap: Chunk overlap override

    Returns:
        List of chunks
    """
    return chunk_documents(docs, chunk_size=chunk_size, chunk_overlap=chunk_overlap)


@dataclass
class IngestSummary:
    added: int
    vector_dim: int
    collection: str
    duration_ms: int
    per_doc_counts: Dict[str, int] = field(default_factory=dict)


def run_ingest_pipeline(
    paths: Sequence[str] | None,
    *,
    documents: Sequence[Document] | None = None,
    embedding_provider: str | None = None,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
    batch_size: int = 256,
) -> IngestSummary:
    started = perf_counter()
    settings = get_settings()
    embedding_provider = embedding_provider or settings.embedding_provider
    embeddings = _instantiate_embeddings(embedding_provider)
    vector_store = QdrantVectorStore()

    if documents is not None:
        docs = list(documents)
        LOGGER.info("Received %d pre-loaded documents", len(docs))
    else:
        if not paths:
            raise IngestPipelineError("No input documents provided.")
        LOGGER.info("Loading documents from %s", paths)
        try:
            with time_block("loading documents", logger_name="ingest"):
                docs = load_documents(paths)
        except Exception as exc:  # pragma: no cover - safety net
            LOGGER.exception("Failed to load documents")
            raise IngestPipelineError(f"Failed to load documents: {exc}") from exc
    LOGGER.info("Loaded %d documents", len(docs))

    with time_block("cleaning documents", logger_name="ingest"):
        cleaned_docs = clean_documents(docs)

    try:
        with time_block("chunking documents", logger_name="ingest"):
            chunks = _chunk_documents_with_strategy(
                cleaned_docs,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )
    except Exception as exc:  # pragma: no cover - safety net
        LOGGER.exception("Failed to chunk documents")
        raise IngestPipelineError(f"Failed to chunk documents: {exc}") from exc
    if not chunks:
        LOGGER.warning("No chunks produced; aborting ingest.")
        duration_ms = int((perf_counter() - started) * 1000)
        return IngestSummary(
            added=0,
            vector_dim=0,
            collection=settings.qdrant_collection,
            duration_ms=duration_ms,
        )

    LOGGER.info("Generated %d chunks; embedding...", len(chunks))

    # Track chunks per document
    doc_chunk_map: Dict[str, int] = defaultdict(int)
    for chunk in chunks:
        doc_id = chunk.metadata.get("doc_id", "unknown")
        doc_chunk_map[doc_id] += 1

    chunk_texts = [chunk.text for chunk in chunks]
    try:
        with time_block("embedding chunks", logger_name="ingest"):
            vectors = embeddings.embed_texts(chunk_texts)
    except Exception as exc:
        LOGGER.exception("Failed to embed chunks")
        raise IngestPipelineError(f"Failed to embed chunks: {exc}") from exc

    try:
        vector_store.ensure_collection(embeddings)
    except (VectorStoreConnectionError, VectorStoreError) as exc:
        raise IngestPipelineError(f"Failed to prepare vector collection: {exc}") from exc

    payloads = [_build_payload(chunk) for chunk in chunks]
    ids = [chunk.id for chunk in chunks]
    try:
        with time_block("upserting vectors", logger_name="ingest"):
            vector_store.upsert(vectors, payloads, ids, batch_size=batch_size)
    except (VectorStoreConnectionError, VectorStoreError) as exc:
        raise IngestPipelineError(f"Failed to upsert vectors: {exc}") from exc

    # Build knowledge graph (if enabled)
    try:
        with time_block("building knowledge graph", logger_name="ingest"):
            graph_result = build_graph_from_chunks(chunks)
        if graph_result.errors:
            LOGGER.warning("Graph build had %d errors", len(graph_result.errors))
    except GraphError as exc:
        LOGGER.warning("Graph build failed (non-fatal): %s", exc)
    except Exception as exc:
        LOGGER.warning("Unexpected graph build error (non-fatal): %s", exc)

    LOGGER.info("Ingest pipeline complete.")
    duration_ms = int((perf_counter() - started) * 1000)
    vector_dim = embeddings.dim()
    return IngestSummary(
        added=len(chunks),
        vector_dim=vector_dim,
        collection=settings.qdrant_collection,
        duration_ms=duration_ms,
        per_doc_counts=dict(doc_chunk_map),
    )


def run_delta_ingest_pipeline(
    paths: Sequence[str] | None,
    *,
    documents: Sequence[Document] | None = None,
    embedding_provider: str | None = None,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
    batch_size: int = 256,
    force_reembed: bool = False,
) -> List[DeltaSummary]:
    """
    Run ingestion pipeline with delta-awareness.

    For each document:
    1. Check if file_hash unchanged → skip
    2. Fetch existing chunks from Qdrant
    3. Compute delta (add/update/delete)
    4. Execute operations (delete first, then upsert)
    5. Return per-file summary

    Args:
        paths: Glob patterns or file paths to ingest
        documents: Pre-loaded documents (alternative to paths)
        embedding_provider: Embedding provider override
        chunk_size: Chunk size override
        chunk_overlap: Chunk overlap override
        batch_size: Batch size for vector operations
        force_reembed: Re-embed all chunks regardless of hash

    Returns:
        List of DeltaSummary per document

    Raises:
        IngestPipelineError: On pipeline failures
    """
    started = perf_counter()
    settings = get_settings()
    embedding_provider = embedding_provider or settings.embedding_provider
    embeddings = _instantiate_embeddings(embedding_provider)
    vector_store = QdrantVectorStore()

    # Load documents
    if documents is not None:
        docs = list(documents)
        LOGGER.info("Received %d pre-loaded documents for delta ingest", len(docs))
    else:
        if not paths:
            raise IngestPipelineError("No input documents provided.")
        LOGGER.info("Loading documents from %s (delta mode)", paths)
        try:
            with time_block("loading documents", logger_name="ingest"):
                docs = load_documents(paths)
        except Exception as exc:  # pragma: no cover - safety net
            LOGGER.exception("Failed to load documents")
            raise IngestPipelineError(f"Failed to load documents: {exc}") from exc

    LOGGER.info("Loaded %d documents", len(docs))

    # Ensure collection exists
    try:
        vector_store.ensure_collection(embeddings)
    except (VectorStoreConnectionError, VectorStoreError) as exc:
        raise IngestPipelineError(f"Failed to prepare vector collection: {exc}") from exc

    # Clean documents
    with time_block("cleaning documents", logger_name="ingest"):
        cleaned_docs = clean_documents(docs)

    # Process each document with delta detection
    summaries: List[DeltaSummary] = []

    for doc in cleaned_docs:
        doc_id = doc.id
        file_name = doc.metadata.get("file_name", "unknown")
        file_hash = doc.metadata.get("file_hash", "")

        try:
            # Fetch existing points for this document
            existing_points = vector_store.get_points_by_doc(
                doc_id, select_payload=["chunk_id", "chunk_hash", "file_hash"], with_vectors=False
            )

            # Short-circuit if file unchanged (unless force_reembed)
            if not force_reembed and should_skip_file(file_hash, existing_points):
                LOGGER.info("Skipping unchanged file: %s (doc_id=%s)", file_name, doc_id)
                summaries.append(
                    DeltaSummary(
                        doc_id=doc_id,
                        file_name=file_name,
                        added=0,
                        updated=0,
                        deleted=0,
                        unchanged=len(existing_points),
                    )
                )
                continue

            # Chunk the document
            chunks = _chunk_documents_with_strategy([doc], chunk_size=chunk_size, chunk_overlap=chunk_overlap)

            if not chunks:
                LOGGER.warning("No chunks produced for %s", file_name)
                summaries.append(
                    DeltaSummary(
                        doc_id=doc_id,
                        file_name=file_name,
                        added=0,
                        updated=0,
                        deleted=0,
                        unchanged=0,
                        error="No chunks produced",
                    )
                )
                continue

            # Compute delta
            summary, operations = compute_delta(
                doc_id, file_name, chunks, existing_points, force_reembed=force_reembed
            )

            # Execute operations if any changes needed
            if summary.changed:
                # Phase 1: Delete obsolete chunks
                if operations.to_delete:
                    LOGGER.debug("Deleting %d chunks for doc_id=%s", len(operations.to_delete), doc_id)
                    vector_store.delete_points_by_ids(operations.to_delete)

                # Phase 2: Upsert (add + update)
                chunks_to_upsert = operations.to_add + operations.to_update
                if chunks_to_upsert:
                    LOGGER.debug(
                        "Upserting %d chunks for doc_id=%s (%d new, %d updated)",
                        len(chunks_to_upsert),
                        doc_id,
                        len(operations.to_add),
                        len(operations.to_update),
                    )

                    # Embed chunks
                    chunk_texts = [chunk.text for chunk in chunks_to_upsert]
                    vectors = embeddings.embed_texts(chunk_texts)

                    # Prepare payloads and IDs
                    payloads = [_build_payload(chunk) for chunk in chunks_to_upsert]
                    ids = [chunk.id for chunk in chunks_to_upsert]

                    # Upsert
                    vector_store.upsert(vectors, payloads, ids, batch_size=batch_size)

                    # Build knowledge graph for upserted chunks (if enabled)
                    try:
                        graph_result = build_graph_from_chunks(chunks_to_upsert)
                        if graph_result.errors:
                            LOGGER.warning("Graph build had %d errors for doc_id=%s", len(graph_result.errors), doc_id)
                    except GraphError as exc:
                        LOGGER.warning("Graph build failed for doc_id=%s (non-fatal): %s", doc_id, exc)
                    except Exception as exc:
                        LOGGER.warning("Unexpected graph build error for doc_id=%s (non-fatal): %s", doc_id, exc)

                LOGGER.info(
                    "Delta for %s: +%d ~%d -%d =%d",
                    file_name,
                    summary.added,
                    summary.updated,
                    summary.deleted,
                    summary.unchanged,
                )
            else:
                LOGGER.info("No changes for %s (doc_id=%s)", file_name, doc_id)

            summaries.append(summary)

        except Exception as exc:
            LOGGER.error("Failed to process %s (doc_id=%s): %s", file_name, doc_id, exc, exc_info=True)
            summaries.append(
                DeltaSummary(
                    doc_id=doc_id,
                    file_name=file_name,
                    added=0,
                    updated=0,
                    deleted=0,
                    unchanged=0,
                    error=str(exc),
                )
            )

    duration_ms = int((perf_counter() - started) * 1000)

    # Log aggregate summary
    total_added = sum(s.added for s in summaries)
    total_updated = sum(s.updated for s in summaries)
    total_deleted = sum(s.deleted for s in summaries)
    total_unchanged = sum(s.unchanged for s in summaries)
    total_errors = sum(1 for s in summaries if s.error)

    LOGGER.info(
        "Delta ingest complete: %d files, +%d ~%d -%d =%d chunks, %d errors, %dms",
        len(summaries),
        total_added,
        total_updated,
        total_deleted,
        total_unchanged,
        total_errors,
        duration_ms,
    )

    return summaries


def _build_payload(chunk: Chunk) -> dict[str, str]:
    """
    Build Qdrant payload from chunk with ingest timestamp.

    Args:
        chunk: Chunk with text and metadata

    Returns:
        Payload dict with text, metadata, and ingest_time
    """
    payload = dict(chunk.metadata)
    payload["text"] = chunk.text

    # Add ingest timestamp (ISO 8601 UTC)
    if "ingest_time" not in payload:
        payload["ingest_time"] = datetime.now(timezone.utc).isoformat()

    return payload


__all__ = ["run_ingest_pipeline", "run_delta_ingest_pipeline", "IngestSummary", "DeltaSummary"]
