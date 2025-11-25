from __future__ import annotations

from typing import Any, Dict, List, Optional, Sequence

from pydantic import BaseModel, ConfigDict, Field


class IngestRequest(BaseModel):
    paths: Sequence[str] = Field(..., description="Glob patterns or explicit paths to ingest.")
    embedding_provider: str | None = Field(default=None)
    chunk_size: int | None = Field(default=None)
    chunk_overlap: int | None = Field(default=None)


class FileIngestResult(BaseModel):
    filename: str
    mime_type: str = Field(..., alias="mimeType")
    added: int
    error: Optional[str] = None
    model_config = ConfigDict(populate_by_name=True)


class DeltaFileIngestResult(BaseModel):
    """Delta-aware per-file ingest result."""

    filename: str
    doc_id: str = Field(..., alias="docId")
    added: int
    updated: int
    deleted: int
    unchanged: int
    error: Optional[str] = None
    model_config = ConfigDict(populate_by_name=True)


class IngestResponse(BaseModel):
    added: int = Field(..., alias="added")
    vector_dim: int = Field(..., alias="vectorDim")
    collection: str
    duration_ms: int = Field(..., alias="durationMs")
    files: List[FileIngestResult] = Field(default_factory=list)
    model_config = ConfigDict(populate_by_name=True)


class DeltaIngestResponse(BaseModel):
    """Delta-aware ingestion response with per-file summaries."""

    files: List[DeltaFileIngestResult]
    vector_dim: int = Field(..., alias="vectorDim")
    collection: str
    duration_ms: int = Field(..., alias="durationMs")
    total_added: int = Field(..., alias="totalAdded")
    total_updated: int = Field(..., alias="totalUpdated")
    total_deleted: int = Field(..., alias="totalDeleted")
    total_unchanged: int = Field(..., alias="totalUnchanged")
    model_config = ConfigDict(populate_by_name=True)


class QueryRequest(BaseModel):
    question: str
    top_k: int | None = Field(default=None, alias="topK")
    filters: Optional[Dict[str, Any]] = None
    recency_days: Optional[int] = Field(
        default=None,
        ge=1,
        alias="recencyDays",
        description="Filter to documents modified within the last N days",
    )
    session_id: Optional[str] = Field(default=None, alias="sessionId")
    embedding_provider: str | None = Field(default=None)
    llm_provider: str | None = Field(default=None)
    enable_classification: bool = Field(
        default=True,
        alias="enableClassification",
        description="Enable query classification and routing",
    )
    override_query_type: Optional[str] = Field(
        default=None,
        alias="overrideQueryType",
        description="Manually override query type classification",
    )
    mmr_enabled: Optional[bool] = Field(
        default=None,
        alias="mmrEnabled",
        description="Enable/disable MMR diversity filtering",
    )
    mmr_lambda: Optional[float] = Field(
        default=None,
        ge=0.0,
        le=1.0,
        alias="mmrLambda",
        description="MMR lambda parameter (0.0=diversity, 1.0=relevance)",
    )
    diversity_mode: Optional[str] = Field(
        default=None,
        alias="diversityMode",
        description="Diversity mode: document, semantic, temporal, or hybrid",
    )
    graph_enabled: Optional[bool] = Field(
        default=None,
        alias="graphEnabled",
        description="Enable/disable graph-based retrieval",
    )
    graph_depth: Optional[int] = Field(
        default=None,
        ge=1,
        le=3,
        alias="graphDepth",
        description="Graph traversal depth (1-3)",
    )
    model_config = ConfigDict(populate_by_name=True)


class Citation(BaseModel):
    id: str
    source: Optional[str] = None


class RetrievedChunk(BaseModel):
    id: str
    text: str
    score: float
    metadata: Dict[str, Any]


class Usage(BaseModel):
    prompt_tokens: Optional[int] = Field(default=None, alias="promptTokens")
    completion_tokens: Optional[int] = Field(default=None, alias="completionTokens")
    model_config = ConfigDict(populate_by_name=True)


class QueryResponseMeta(BaseModel):
    rerank_provider: Optional[str] = Field(default=None, alias="rerankProvider")
    query_type: Optional[str] = Field(default=None, alias="queryType")
    classification_confidence: Optional[float] = Field(default=None, alias="classificationConfidence")
    entities_detected: Optional[List[str]] = Field(default=None, alias="entitiesDetected")
    routing_strategy: Optional[Dict[str, Any]] = Field(default=None, alias="routingStrategy")
    diversity_metadata: Optional[Dict[str, Any]] = Field(default=None, alias="diversityMetadata")
    graph_entities_found: Optional[List[str]] = Field(default=None, alias="graphEntitiesFound")
    graph_chunks_added: Optional[int] = Field(default=None, alias="graphChunksAdded")
    retrieval_sources: Optional[Dict[str, int]] = Field(default=None, alias="retrievalSources")
    model_config = ConfigDict(populate_by_name=True)


class QueryResponse(BaseModel):
    answer: str
    citations: List[Citation]
    snippets: List[RetrievedChunk]
    usage: Optional[Usage] = None
    meta: Optional[QueryResponseMeta] = None
    model_config = ConfigDict(populate_by_name=True)


# Web Ingestion Schemas


class WikipediaIngestRequest(BaseModel):
    """Request to ingest Wikipedia articles with optional recursive crawling."""

    titles: List[str] = Field(..., description="List of Wikipedia article titles")
    language: Optional[str] = Field(default="en", description="Wikipedia language code")
    embedding_provider: Optional[str] = Field(default=None, alias="embeddingProvider")
    chunk_size: Optional[int] = Field(default=None, alias="chunkSize")
    chunk_overlap: Optional[int] = Field(default=None, alias="chunkOverlap")
    use_cache: Optional[bool] = Field(default=True, alias="useCache")

    # Recursive crawl parameters
    recursive_depth: int = Field(default=0, ge=0, le=3, alias="recursiveDepth")
    max_links_per_page: int = Field(default=10, ge=1, le=20, alias="maxLinksPerPage")
    link_selection_strategy: str = Field(default="first", alias="linkSelectionStrategy")
    total_page_limit: int = Field(default=50, ge=1, le=100, alias="totalPageLimit")
    exclude_patterns: List[str] = Field(
        default_factory=lambda: ["List of", "Category:", "Template:"],
        alias="excludePatterns",
    )
    rate_limit_delay_ms: int = Field(default=100, ge=50, le=1000, alias="rateLimitDelayMs")

    model_config = ConfigDict(populate_by_name=True)


class GoogleSearchIngestRequest(BaseModel):
    """Request to ingest Google Search results."""

    query: str = Field(..., description="Search query")
    max_results: int = Field(default=10, ge=1, le=100, alias="maxResults")
    fetch_full_content: Optional[bool] = Field(default=None, alias="fetchFullContent")
    embedding_provider: Optional[str] = Field(default=None, alias="embeddingProvider")
    chunk_size: Optional[int] = Field(default=None, alias="chunkSize")
    chunk_overlap: Optional[int] = Field(default=None, alias="chunkOverlap")
    use_cache: Optional[bool] = Field(default=True, alias="useCache")
    model_config = ConfigDict(populate_by_name=True)


class URLIngestRequest(BaseModel):
    """Request to ingest content from URLs."""

    urls: List[str] = Field(..., description="List of URLs to ingest")
    embedding_provider: Optional[str] = Field(default=None, alias="embeddingProvider")
    chunk_size: Optional[int] = Field(default=None, alias="chunkSize")
    chunk_overlap: Optional[int] = Field(default=None, alias="chunkOverlap")
    use_cache: Optional[bool] = Field(default=True, alias="useCache")
    model_config = ConfigDict(populate_by_name=True)


class WebIngestResult(BaseModel):
    """Individual web ingestion result."""

    source: str = Field(..., description="Source identifier (title, URL, etc.)")
    source_type: str = Field(..., alias="sourceType")
    chunks_added: int = Field(..., alias="chunksAdded")
    error: Optional[str] = None
    model_config = ConfigDict(populate_by_name=True)


class WebIngestResponse(BaseModel):
    """Response from web ingestion endpoints."""

    results: List[WebIngestResult]
    total_chunks: int = Field(..., alias="totalChunks")
    vector_dim: int = Field(..., alias="vectorDim")
    collection: str
    duration_ms: int = Field(..., alias="durationMs")
    model_config = ConfigDict(populate_by_name=True)


# Admin API Schemas


class CollectionInfo(BaseModel):
    """Basic collection information."""

    name: str
    vectors_count: int = Field(..., alias="vectorsCount")
    status: str
    model_config = ConfigDict(populate_by_name=True)


class FlushCollectionRequest(BaseModel):
    """Request to flush a collection."""

    collection: Optional[str] = None


class FlushCollectionResponse(BaseModel):
    """Response from flush operation."""

    collection: str
    deleted: int


class DeleteCollectionResponse(BaseModel):
    """Response from delete collection operation."""

    name: str
    deleted: bool


class RecreateCollectionResponse(BaseModel):
    """Response from recreate collection operation."""

    name: str
    recreated: bool
    vector_dim: int = Field(..., alias="vectorDim")
    model_config = ConfigDict(populate_by_name=True)


class CollectionStatsResponse(BaseModel):
    """Detailed collection statistics."""

    name: str
    vectors_count: int = Field(..., alias="vectorsCount")
    indexed_vectors_count: Optional[int] = Field(None, alias="indexedVectorsCount")
    points_count: Optional[int] = Field(None, alias="pointsCount")
    segments_count: Optional[int] = Field(None, alias="segmentsCount")
    status: str
    optimizer_status: Optional[str] = Field(None, alias="optimizerStatus")
    vector_dim: Optional[int] = Field(None, alias="vectorDim")
    distance: Optional[str] = None
    model_config = ConfigDict(populate_by_name=True)


class DebugQueryRequest(BaseModel):
    """Request for debug search."""

    query: str
    top_k: int = Field(default=5, alias="topK")
    filters: Optional[Dict[str, Any]] = None
    include_payload: bool = Field(default=True, alias="includePayload")
    include_vector: bool = Field(default=False, alias="includeVector")
    model_config = ConfigDict(populate_by_name=True)


class DebugQueryResultItem(BaseModel):
    """Single result item from debug search."""

    id: str
    score: float
    payload: Optional[Dict[str, Any]] = None
    vector: Optional[List[float]] = None


class DebugQueryResponse(BaseModel):
    """Response from debug query."""

    items: List[DebugQueryResultItem]
    took_ms: int = Field(..., alias="tookMs")
    model_config = ConfigDict(populate_by_name=True)


class PointListItem(BaseModel):
    """Single point in list response."""

    id: str
    payload: Dict[str, Any]
    vector_length: Optional[int] = Field(None, alias="vectorLength")
    model_config = ConfigDict(populate_by_name=True)


class ListPointsResponse(BaseModel):
    """Response from list points endpoint."""

    points: List[PointListItem]
    total: int
    limit: int
    offset: int
    model_config = ConfigDict(populate_by_name=True)


class DeleteDocResponse(BaseModel):
    """Response from delete document operation."""

    doc_id: str = Field(..., alias="docId")
    deleted: int
    model_config = ConfigDict(populate_by_name=True)


class PointDetailResponse(BaseModel):
    """Detailed point response."""

    id: str
    payload: Dict[str, Any]
    vector: Optional[List[float]] = None
    model_config = ConfigDict(populate_by_name=True)
