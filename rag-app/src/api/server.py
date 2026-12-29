from __future__ import annotations

from datetime import datetime, timezone
from typing import List

from fastapi import FastAPI, File, Form, HTTPException, Query, UploadFile

from api.admin import router as admin_router
from api.schemas import (
    DeltaFileIngestResult,
    DeltaIngestResponse,
    FileIngestResult,
    IngestRequest,
    IngestResponse,
    QueryRequest,
    QueryResponse,
    QueryResponseMeta,
    RetrievedChunk,
)
from api.web_ingest import router as web_ingest_router
from config.settings import get_settings
from data.extractors import detect_file_type, extract_text_from_docx, extract_text_from_pdf
from data.loaders import document_from_text
from pipeline.errors import IngestPipelineError, QueryPipelineError
from pipeline.ingest_pipeline import IngestSummary, run_delta_ingest_pipeline, run_ingest_pipeline
from pipeline.query_pipeline import run_query_pipeline
from utils.logging import get_logger
from vectorstore.errors import VectorStoreConnectionError, VectorStoreError
from vectorstore.qdrant_store import QdrantVectorStore

app = FastAPI(title="RAG Sample API")
app.include_router(admin_router)
app.include_router(web_ingest_router)
LOGGER = get_logger("api")


@app.post("/ingest")
async def ingest_files(
    files: List[UploadFile] = File(...),
    embedding_provider: str | None = Form(default=None),
    chunk_size: int | None = Form(default=None),
    chunk_overlap: int | None = Form(default=None),
    delta: bool = Query(default=False, description="Enable delta-aware ingestion"),
    force: bool = Query(default=False, description="Force re-embed all chunks (delta mode only)"),
) -> IngestResponse | DeltaIngestResponse:
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")

    documents = []
    file_results: List[FileIngestResult] = []
    uploaded_at = datetime.now(timezone.utc).isoformat()

    # Phase 1: Extract text from each file
    for file in files:
        content = await file.read()
        if not content:
            file_results.append(
                FileIngestResult(
                    filename=file.filename or "unknown",
                    mime_type=file.content_type or "application/octet-stream",
                    added=0,
                    error="File is empty",
                )
            )
            continue

        try:
            file_type = detect_file_type(file.filename or "", file.content_type)

            if file_type in ("text", "markdown"):
                try:
                    text = content.decode("utf-8")
                except UnicodeDecodeError as exc:
                    raise ValueError(f"Invalid UTF-8 encoding: {exc}")
            elif file_type == "pdf":
                text = extract_text_from_pdf(content)
            elif file_type == "docx":
                text = extract_text_from_docx(content)
            else:
                raise ValueError(f"Unsupported file type: {file_type}")

            if not text.strip():
                raise ValueError("File contains no extractable text")

            doc = document_from_text(
                name=file.filename or "unknown",
                text=text,
                extra_metadata={
                    "mime_type": file.content_type or "application/octet-stream",
                    "uploaded_at": uploaded_at,
                    "file_type": file_type,
                },
            )
            documents.append(doc)

            # Placeholder result (will update after pipeline)
            file_results.append(
                FileIngestResult(
                    filename=file.filename or "unknown",
                    mime_type=file.content_type or "application/octet-stream",
                    added=0,
                    error=None,
                )
            )

            LOGGER.info(
                "Extracted %d characters from %s (type=%s)",
                len(text),
                file.filename,
                file_type,
            )

        except Exception as exc:
            LOGGER.error("Failed to process file %s: %s", file.filename, exc, exc_info=True)
            file_results.append(
                FileIngestResult(
                    filename=file.filename or "unknown",
                    mime_type=file.content_type or "application/octet-stream",
                    added=0,
                    error=str(exc),
                )
            )

    if not documents:
        raise HTTPException(status_code=400, detail="All files failed to process.")

    # Phase 2: Run pipeline on successfully extracted documents
    try:
        if delta:
            # Delta-aware ingestion
            LOGGER.info("Running delta-aware ingestion (force=%s)", force)
            summaries = run_delta_ingest_pipeline(
                None,
                documents=documents,
                embedding_provider=embedding_provider,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                force_reembed=force,
            )

            # Convert DeltaSummary to DeltaFileIngestResult
            delta_file_results = []
            for summary in summaries:
                delta_file_results.append(
                    DeltaFileIngestResult(
                        filename=summary.file_name,
                        doc_id=summary.doc_id,
                        added=summary.added,
                        updated=summary.updated,
                        deleted=summary.deleted,
                        unchanged=summary.unchanged,
                        error=summary.error,
                    )
                )

            # Calculate totals
            total_added = sum(s.added for s in summaries)
            total_updated = sum(s.updated for s in summaries)
            total_deleted = sum(s.deleted for s in summaries)
            total_unchanged = sum(s.unchanged for s in summaries)

            # Get settings for collection info
            settings = get_settings()
            from embeddings.openai_embedder import OpenAIEmbedder

            embeddings = OpenAIEmbedder()  # Temporary for vector_dim
            vector_dim = embeddings.dim()

            # Calculate approximate duration (in ms)
            duration_ms = 0  # TODO: track in run_delta_ingest_pipeline

            return DeltaIngestResponse(
                files=delta_file_results,
                vector_dim=vector_dim,
                collection=settings.qdrant_collection,
                duration_ms=duration_ms,
                total_added=total_added,
                total_updated=total_updated,
                total_deleted=total_deleted,
                total_unchanged=total_unchanged,
            )
        else:
            # Regular ingestion (backward compatible)
            summary = run_ingest_pipeline(
                None,
                documents=documents,
                embedding_provider=embedding_provider,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
            )

            # Update file_results with chunk counts from pipeline
            for result in file_results:
                if result.error is None:
                    # Find matching doc_id in per_doc_counts
                    for doc_id, count in summary.per_doc_counts.items():
                        if result.filename in doc_id:
                            result.added = count
                            break

            successful_count = sum(1 for r in file_results if r.error is None)
            failed_count = len(file_results) - successful_count
            LOGGER.info(
                "Ingested %d files: %d succeeded, %d failed",
                len(file_results),
                successful_count,
                failed_count,
            )

            return IngestResponse(
                added=summary.added,
                vector_dim=summary.vector_dim,
                collection=summary.collection,
                duration_ms=summary.duration_ms,
                files=file_results,
            )

    except IngestPipelineError as exc:
        LOGGER.error("Ingest pipeline failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/ingest/paths", response_model=IngestResponse)
def ingest_paths(request: IngestRequest) -> IngestResponse:
    if not request.paths:
        raise HTTPException(status_code=400, detail="No paths supplied.")
    try:
        summary = run_ingest_pipeline(
            request.paths,
            embedding_provider=request.embedding_provider,
            chunk_size=request.chunk_size,
            chunk_overlap=request.chunk_overlap,
        )
    except IngestPipelineError as exc:
        LOGGER.error("Ingest failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return _summary_to_response(summary)


@app.post("/query", response_model=QueryResponse)
def query(request: QueryRequest) -> QueryResponse:
    from config.settings import get_settings

    try:
        result = run_query_pipeline(
            request.question,
            top_k=request.top_k,
            filters=request.filters,
            recency_days=request.recency_days,
            embedding_provider=request.embedding_provider,
            llm_provider=request.llm_provider,
            session_id=request.session_id,
            enable_classification=request.enable_classification,
            override_query_type=request.override_query_type,
        )
    except QueryPipelineError as exc:
        LOGGER.error("Query failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    LOGGER.info("Answered question '%s'", request.question)

    # Build metadata
    settings = get_settings()
    classification_metadata = result.get("classification_metadata", {})
    graph_metadata = result.get("graph_metadata", {})
    meta = QueryResponseMeta(
        rerank_provider=settings.rerank_provider if settings.rerank_enabled else None,
        query_type=classification_metadata.get("query_type"),
        classification_confidence=classification_metadata.get("classification_confidence"),
        entities_detected=classification_metadata.get("entities_detected"),
        routing_strategy=classification_metadata.get("routing_strategy"),  # Only in debug mode
        graph_entities_found=graph_metadata.get("entities_found"),
        graph_chunks_added=graph_metadata.get("graph_chunks_retrieved"),
    )

    return QueryResponse(
        answer=result["answer"],
        citations=result["citations"],
        snippets=[RetrievedChunk(**chunk) for chunk in result["snippets"]],
        usage=result.get("usage"),
        meta=meta,
    )


@app.get("/health")
def health() -> dict[str, object]:
    from graph import health_check as graph_health_check

    store = QdrantVectorStore()
    try:
        collections = store.health_check()
    except VectorStoreConnectionError as exc:  # pragma: no cover - I/O
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except VectorStoreError as exc:  # pragma: no cover - I/O
        raise HTTPException(status_code=500, detail=str(exc)) from exc

    # Get graph health (non-fatal if fails)
    try:
        graph_status = graph_health_check()
    except Exception as exc:
        graph_status = {"status": "error", "error": str(exc)}

    return {
        "status": "ok",
        "collection_count": len(collections.collections),
        "collections": [col.name for col in collections.collections],
        "graph": graph_status,
    }


def _summary_to_response(summary: IngestSummary) -> IngestResponse:
    return IngestResponse(
        added=summary.added,
        vector_dim=summary.vector_dim,
        collection=summary.collection,
        duration_ms=summary.duration_ms,
    )
