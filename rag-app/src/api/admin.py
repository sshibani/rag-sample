"""Admin API endpoints for datastore management."""

from __future__ import annotations

import time
from typing import List

from fastapi import APIRouter, HTTPException, Query

from api.schemas import (
    CollectionInfo,
    CollectionStatsResponse,
    DebugQueryRequest,
    DebugQueryResponse,
    DebugQueryResultItem,
    DeleteCollectionResponse,
    DeleteDocResponse,
    FlushCollectionRequest,
    FlushCollectionResponse,
    ListPointsResponse,
    PointDetailResponse,
    PointListItem,
    RecreateCollectionResponse,
)
from config.settings import get_settings
from embeddings.openai_embedder import OpenAIEmbedder
from utils.logging import get_logger
from vectorstore.errors import VectorStoreError
from vectorstore.qdrant_store import QdrantVectorStore

router = APIRouter(prefix="/admin", tags=["admin"])
LOGGER = get_logger("api.admin")


@router.get("/collections", response_model=List[CollectionInfo])
def list_collections() -> List[CollectionInfo]:
    """List all collections with basic info."""
    settings = get_settings()
    if not settings.admin_api_enabled:
        raise HTTPException(status_code=403, detail="Admin API is disabled")

    try:
        store = QdrantVectorStore()
        collections_response = store.list_collections()

        return [
            CollectionInfo(
                name=col.name,
                vectors_count=col.vectors_count or 0,
                status=col.status.value if hasattr(col.status, "value") else str(col.status),
            )
            for col in collections_response.collections
        ]
    except VectorStoreError as exc:
        LOGGER.error("Failed to list collections: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/collections/flush", response_model=FlushCollectionResponse)
def flush_collection(request: FlushCollectionRequest) -> FlushCollectionResponse:
    """Delete all points in a collection while keeping the schema."""
    settings = get_settings()
    if not settings.admin_api_enabled:
        raise HTTPException(status_code=403, detail="Admin API is disabled")

    collection = request.collection or settings.qdrant_collection

    try:
        store = QdrantVectorStore(collection_name=collection)
        deleted_count = store.flush_collection()

        LOGGER.info("Flushed collection '%s': deleted %d points", collection, deleted_count)
        return FlushCollectionResponse(collection=collection, deleted=deleted_count)
    except VectorStoreError as exc:
        LOGGER.error("Failed to flush collection '%s': %s", collection, exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.delete("/collections/{name}", response_model=DeleteCollectionResponse)
def delete_collection(name: str) -> DeleteCollectionResponse:
    """Delete an entire collection (schema + data)."""
    settings = get_settings()
    if not settings.admin_api_enabled:
        raise HTTPException(status_code=403, detail="Admin API is disabled")

    try:
        store = QdrantVectorStore(collection_name=name)
        store.delete_collection(name)

        LOGGER.info("Deleted collection '%s'", name)
        return DeleteCollectionResponse(name=name, deleted=True)
    except VectorStoreError as exc:
        LOGGER.error("Failed to delete collection '%s': %s", name, exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/collections/{name}/recreate", response_model=RecreateCollectionResponse)
def recreate_collection(name: str) -> RecreateCollectionResponse:
    """Recreate a collection with current vector params."""
    settings = get_settings()
    if not settings.admin_api_enabled:
        raise HTTPException(status_code=403, detail="Admin API is disabled")

    try:
        # Get vector dimension from embedding provider
        embeddings = OpenAIEmbedder()
        vector_dim = embeddings.dim()

        store = QdrantVectorStore(collection_name=name)
        store.recreate_collection(name, vector_dim)

        LOGGER.info("Recreated collection '%s' with vector_dim=%d", name, vector_dim)
        return RecreateCollectionResponse(name=name, recreated=True, vector_dim=vector_dim)
    except VectorStoreError as exc:
        LOGGER.error("Failed to recreate collection '%s': %s", name, exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/collections/{name}/stats", response_model=CollectionStatsResponse)
def get_collection_stats(name: str) -> CollectionStatsResponse:
    """Get detailed statistics for a collection."""
    settings = get_settings()
    if not settings.admin_api_enabled:
        raise HTTPException(status_code=403, detail="Admin API is disabled")

    try:
        store = QdrantVectorStore(collection_name=name)
        info = store.get_collection_stats(name)

        # Extract relevant fields from CollectionInfo
        config = info.config
        vector_config = config.params.vectors if hasattr(config.params, "vectors") else None

        return CollectionStatsResponse(
            name=info.name if hasattr(info, "name") else name,
            vectors_count=info.vectors_count or 0,
            indexed_vectors_count=info.indexed_vectors_count,
            points_count=info.points_count,
            segments_count=info.segments_count,
            status=info.status.value if hasattr(info.status, "value") else str(info.status),
            optimizer_status=(
                info.optimizer_status.value
                if hasattr(info, "optimizer_status") and hasattr(info.optimizer_status, "value")
                else None
            ),
            vector_dim=vector_config.size if vector_config and hasattr(vector_config, "size") else None,
            distance=(
                vector_config.distance.value
                if vector_config and hasattr(vector_config, "distance") and hasattr(vector_config.distance, "value")
                else None
            ),
        )
    except VectorStoreError as exc:
        LOGGER.error("Failed to get stats for collection '%s': %s", name, exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.post("/query", response_model=DebugQueryResponse)
def debug_query(request: DebugQueryRequest) -> DebugQueryResponse:
    """Perform a debug search without LLM."""
    settings = get_settings()
    if not settings.admin_api_enabled:
        raise HTTPException(status_code=403, detail="Admin API is disabled")

    try:
        # Embed the query
        embeddings = OpenAIEmbedder()
        start_time = time.time()
        query_vectors = embeddings.embed_texts([request.query])
        query_vector = query_vectors[0]

        # Search vector store
        store = QdrantVectorStore()
        results = store.debug_search(
            query_vector,
            top_k=request.top_k,
            filters=request.filters,
            with_payload=request.include_payload,
            with_vectors=request.include_vector,
        )

        took_ms = int((time.time() - start_time) * 1000)

        # Convert to response format
        items = [
            DebugQueryResultItem(
                id=str(result.id),
                score=result.score,
                payload=result.payload if request.include_payload else None,
                vector=result.vector if request.include_vector else None,
            )
            for result in results
        ]

        LOGGER.debug("Debug query '%s' returned %d results in %dms", request.query, len(items), took_ms)
        return DebugQueryResponse(items=items, took_ms=took_ms)
    except VectorStoreError as exc:
        LOGGER.error("Debug query failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/docs", response_model=ListPointsResponse)
def list_docs(
    doc_id: str | None = Query(default=None, alias="docId"),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> ListPointsResponse:
    """List points with optional filtering by doc_id."""
    settings = get_settings()
    if not settings.admin_api_enabled:
        raise HTTPException(status_code=403, detail="Admin API is disabled")

    try:
        store = QdrantVectorStore()
        records, total_count = store.list_points(doc_id=doc_id, limit=limit, offset=offset, with_vectors=False)

        # Convert to response format
        points = [
            PointListItem(
                id=str(record.id),
                payload=record.payload or {},
                vector_length=len(record.vector) if record.vector else None,
            )
            for record in records
        ]

        LOGGER.debug("Listed %d points (total=%d, doc_id=%s)", len(points), total_count, doc_id)
        return ListPointsResponse(points=points, total=total_count, limit=limit, offset=offset)
    except VectorStoreError as exc:
        LOGGER.error("Failed to list docs: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.delete("/docs/{doc_id}", response_model=DeleteDocResponse)
def delete_doc(doc_id: str) -> DeleteDocResponse:
    """Delete all points belonging to a document."""
    settings = get_settings()
    if not settings.admin_api_enabled:
        raise HTTPException(status_code=403, detail="Admin API is disabled")

    try:
        store = QdrantVectorStore()
        deleted_count = store.delete_points_by_doc(doc_id)

        LOGGER.info("Deleted %d points for doc_id='%s'", deleted_count, doc_id)
        return DeleteDocResponse(doc_id=doc_id, deleted=deleted_count)
    except VectorStoreError as exc:
        LOGGER.error("Failed to delete doc '%s': %s", doc_id, exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/points/{point_id}", response_model=PointDetailResponse)
def get_point(
    point_id: str,
    with_vectors: bool = Query(default=False, alias="withVectors"),
) -> PointDetailResponse:
    """Get a single point by ID."""
    settings = get_settings()
    if not settings.admin_api_enabled:
        raise HTTPException(status_code=403, detail="Admin API is disabled")

    try:
        store = QdrantVectorStore()
        record = store.get_point(point_id, with_vectors=with_vectors)

        if not record:
            raise HTTPException(status_code=404, detail=f"Point '{point_id}' not found")

        LOGGER.debug("Retrieved point '%s'", point_id)
        return PointDetailResponse(
            id=str(record.id),
            payload=record.payload or {},
            vector=record.vector if with_vectors else None,
        )
    except VectorStoreError as exc:
        LOGGER.error("Failed to get point '%s': %s", point_id, exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc)) from exc
