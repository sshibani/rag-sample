from __future__ import annotations

import os
import warnings
from functools import lru_cache
from pathlib import Path
from typing import Literal, Mapping, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, model_validator

from utils.logging import get_logger


LOGGER = get_logger("config")
_ENV_PATH = Path(__file__).resolve().parents[2] / ".env"
if _ENV_PATH.exists():
    load_dotenv(_ENV_PATH)
else:
    load_dotenv()


def _is_truthy(value: str) -> bool:
    return value.lower() in {"1", "true", "yes", "on"}


def _prepare_environment(env: Mapping[str, str]) -> dict[str, str]:
    prepared: dict[str, str] = dict(env)
    legacy_flag = prepared.get("QDRANT_USE_GRPC")
    mode = prepared.get("QDRANT_MODE")

    if legacy_flag is not None and mode is None:
        if _is_truthy(legacy_flag):
            LOGGER.warning("QDRANT_USE_GRPC is deprecated; treating as QDRANT_MODE=grpc.")
            prepared["QDRANT_MODE"] = "grpc"
        else:
            LOGGER.warning("QDRANT_USE_GRPC is deprecated; defaulting to REST mode.")

    if prepared.get("QDRANT_GRPC_PORT") and prepared.get("QDRANT_MODE") is None:
        LOGGER.warning(
            "QDRANT_GRPC_PORT is set but QDRANT_MODE is not. "
            "REST mode will be used; set QDRANT_MODE=grpc to activate gRPC."
        )

    provider = prepared.get("RERANK_PROVIDER")
    if provider is not None:
        normalized = provider.strip().lower()
        prepared["RERANK_PROVIDER"] = normalized or "none"

    return prepared


class Settings(BaseModel):
    openai_api_key: Optional[str] = Field(default=None, alias="OPENAI_API_KEY")

    qdrant_mode: Literal["rest", "grpc"] = Field(default="rest", alias="QDRANT_MODE")
    qdrant_host: str = Field(default="localhost", alias="QDRANT_HOST")
    qdrant_http_port: int = Field(default=6333, alias="QDRANT_HTTP_PORT", ge=1, le=65535)
    qdrant_grpc_port: int = Field(default=6334, alias="QDRANT_GRPC_PORT", ge=1, le=65535)
    qdrant_tls: bool = Field(default=False, alias="QDRANT_TLS")
    qdrant_collection: str = Field(default="docs", alias="QDRANT_COLLECTION")
    qdrant_api_key: Optional[str] = Field(default=None, alias="QDRANT_API_KEY")
    qdrant_timeout: int = Field(default=60, alias="QDRANT_TIMEOUT", ge=5)

    embedding_provider: str = Field(default="openai", alias="EMBEDDING_PROVIDER")
    embedding_model: str = Field(default="text-embedding-3-small", alias="EMBEDDING_MODEL")

    llm_provider: str = Field(default="openai", alias="LLM_PROVIDER")
    llm_model: str = Field(default="gpt-4o-mini", alias="LLM_MODEL")
    llm_temperature: float = Field(default=0.1, alias="LLM_TEMPERATURE")

    chunk_size: int = Field(default=800, alias="CHUNK_SIZE")
    chunk_overlap: int = Field(default=120, alias="CHUNK_OVERLAP")
    default_top_k: int = Field(default=5, alias="DEFAULT_TOP_K")

    # Hybrid retrieval settings
    hybrid_enabled: bool = Field(default=False, alias="HYBRID_ENABLED")
    hybrid_sparse_top_k: int = Field(default=50, alias="HYBRID_SPARSE_TOP_K", ge=1)
    hybrid_dense_weight: float = Field(default=0.5, alias="HYBRID_DENSE_WEIGHT", ge=0.0, le=1.0)
    hybrid_sparse_weight: float = Field(default=0.5, alias="HYBRID_SPARSE_WEIGHT", ge=0.0, le=1.0)
    hybrid_rrf_k: int = Field(default=60, alias="HYBRID_RRF_K", ge=1)
    hybrid_fusion_method: Literal["rrf", "score"] = Field(default="rrf", alias="HYBRID_FUSION_METHOD")
    bm25_index_path: str = Field(default=".cache/bm25_index.pkl", alias="BM25_INDEX_PATH")

    # Query rewriting settings
    rewrite_enabled: bool = Field(default=False, alias="REWRITE_ENABLED")
    rewrite_mode: Literal["heuristic", "llm"] = Field(default="heuristic", alias="REWRITE_MODE")
    acronym_dict_path: str = Field(default=".cache/acronym_dict.json", alias="ACRONYM_DICT_PATH")

    # Query classification settings
    query_classification_enabled: bool = Field(default=True, alias="QUERY_CLASSIFICATION_ENABLED")
    classifier_type: Literal["rule", "ml"] = Field(default="rule", alias="CLASSIFIER_TYPE")
    classifier_confidence_threshold: float = Field(
        default=0.6, alias="CLASSIFIER_CONFIDENCE_THRESHOLD", ge=0.0, le=1.0
    )
    entity_extraction_enabled: bool = Field(default=True, alias="ENTITY_EXTRACTION_ENABLED")
    entity_boost_factor: float = Field(default=1.5, alias="ENTITY_BOOST_FACTOR", ge=1.0)
    entity_expansion_dict_path: Optional[str] = Field(
        default=None, alias="ENTITY_EXPANSION_DICT_PATH"
    )

    debug: bool = Field(default=False, alias="DEBUG")
    admin_api_enabled: bool = Field(default=True, alias="ADMIN_API_ENABLED")
    rerank_provider: Literal["none", "bge", "cohere", "jina", "voyage", "llm"] = Field(
        default="none", alias="RERANK_PROVIDER"
    )
    rerank_ann_k: int = Field(default=32, alias="RERANK_ANN_K", ge=1)
    rerank_top_k: int = Field(default=6, alias="RERANK_TOP_K", ge=1)
    rerank_batch_size: int = Field(default=16, alias="RERANK_BATCH_SIZE", ge=1)
    rerank_timeout_ms: int = Field(default=1500, alias="RERANK_TIMEOUT_MS", ge=100)
    rerank_min_query_tokens: int = Field(default=2, alias="RERANK_MIN_QUERY_TOKENS", ge=0)
    rerank_max_chars_per_chunk: int = Field(default=2000, alias="RERANK_MAX_CHARS_PER_CHUNK", ge=100)
    rerank_diversity_per_doc: int = Field(default=3, alias="RERANK_DIVERSITY_PER_DOC", ge=0)
    rerank_score_stddev_threshold: float = Field(default=0.05, alias="RERANK_SCORE_STDDEV_THRESHOLD", ge=0.0)
    cohere_api_key: Optional[str] = Field(default=None, alias="COHERE_API_KEY")
    jina_api_key: Optional[str] = Field(default=None, alias="JINA_API_KEY")
    voyage_api_key: Optional[str] = Field(default=None, alias="VOYAGE_API_KEY")

    # MMR diversity settings
    mmr_enabled: bool = Field(default=True, alias="MMR_ENABLED")
    mmr_lambda: float = Field(default=0.7, alias="MMR_LAMBDA", ge=0.0, le=1.0)
    diversity_mode: Literal["document", "semantic", "temporal", "hybrid"] = Field(
        default="hybrid", alias="DIVERSITY_MODE"
    )
    diversity_per_doc: int = Field(default=2, alias="DIVERSITY_PER_DOC", ge=0)
    diversity_temporal_enabled: bool = Field(default=False, alias="DIVERSITY_TEMPORAL_ENABLED")
    diversity_temporal_recent_days: int = Field(default=30, alias="DIVERSITY_TEMPORAL_RECENT_DAYS", ge=1)

    # Web scraping settings
    web_scraper_user_agent: str = Field(default="RAGBot/1.0", alias="WEB_SCRAPER_USER_AGENT")
    web_scraper_timeout_seconds: int = Field(default=10, alias="WEB_SCRAPER_TIMEOUT_SECONDS", ge=1)
    web_scraper_max_retries: int = Field(default=3, alias="WEB_SCRAPER_MAX_RETRIES", ge=1)

    # Wikipedia connector settings
    wikipedia_enabled: bool = Field(default=True, alias="WIKIPEDIA_ENABLED")
    wikipedia_language: str = Field(default="en", alias="WIKIPEDIA_LANGUAGE")
    rate_limit_wikipedia: int = Field(default=50, alias="RATE_LIMIT_WIKIPEDIA", ge=1)

    # Google Search settings
    google_search_enabled: bool = Field(default=False, alias="GOOGLE_SEARCH_ENABLED")
    google_api_key: Optional[str] = Field(default=None, alias="GOOGLE_API_KEY")
    google_search_engine_id: Optional[str] = Field(default=None, alias="GOOGLE_SEARCH_ENGINE_ID")
    google_max_results: int = Field(default=10, alias="GOOGLE_MAX_RESULTS", ge=1, le=100)
    google_fetch_full_content: bool = Field(default=False, alias="GOOGLE_FETCH_FULL_CONTENT")

    # Cache settings
    cache_enabled: bool = Field(default=True, alias="CACHE_ENABLED")
    cache_db_path: str = Field(default=".cache/web_content.db", alias="CACHE_DB_PATH")
    cache_ttl_wikipedia: int = Field(default=86400, alias="CACHE_TTL_WIKIPEDIA", ge=0)  # 24 hours
    cache_ttl_google: int = Field(default=604800, alias="CACHE_TTL_GOOGLE", ge=0)  # 7 days
    cache_ttl_web: int = Field(default=604800, alias="CACHE_TTL_WEB", ge=0)  # 7 days

    # Neo4j settings
    neo4j_enabled: bool = Field(default=False, alias="NEO4J_ENABLED")
    neo4j_uri: str = Field(default="bolt://localhost:7687", alias="NEO4J_URI")
    neo4j_user: str = Field(default="neo4j", alias="NEO4J_USER")
    neo4j_password: Optional[str] = Field(default=None, alias="NEO4J_PASSWORD")
    neo4j_database: str = Field(default="neo4j", alias="NEO4J_DATABASE")
    neo4j_max_connection_pool_size: int = Field(
        default=50, alias="NEO4J_MAX_CONNECTION_POOL_SIZE", ge=1
    )
    neo4j_connection_timeout: int = Field(
        default=30, alias="NEO4J_CONNECTION_TIMEOUT", ge=5
    )

    # Graph entity extraction settings
    graph_entity_extraction_enabled: bool = Field(
        default=True, alias="GRAPH_ENTITY_EXTRACTION_ENABLED"
    )
    graph_entity_types: str = Field(
        default="PERSON,ORG,GPE,PRODUCT,EVENT,WORK_OF_ART,LAW,LANGUAGE",
        alias="GRAPH_ENTITY_TYPES",
    )
    graph_concept_extraction_enabled: bool = Field(
        default=False, alias="GRAPH_CONCEPT_EXTRACTION_ENABLED"
    )
    graph_batch_size: int = Field(default=500, alias="GRAPH_BATCH_SIZE", ge=1)
    graph_text_preview_length: int = Field(
        default=200, alias="GRAPH_TEXT_PREVIEW_LENGTH", ge=50
    )

    # Graph retrieval settings (Phase 2)
    graph_retrieval_enabled: bool = Field(
        default=False, alias="GRAPH_RETRIEVAL_ENABLED"
    )
    graph_traversal_depth: int = Field(
        default=1, alias="GRAPH_TRAVERSAL_DEPTH", ge=1, le=3
    )
    graph_max_entities: int = Field(
        default=10, alias="GRAPH_MAX_ENTITIES", ge=1, le=50
    )
    graph_retrieval_top_k: int = Field(
        default=20, alias="GRAPH_RETRIEVAL_TOP_K", ge=1
    )
    graph_retrieval_weight: float = Field(
        default=0.3, alias="GRAPH_RETRIEVAL_WEIGHT", ge=0.0, le=1.0
    )
    vector_retrieval_weight: float = Field(
        default=0.7, alias="VECTOR_RETRIEVAL_WEIGHT", ge=0.0, le=1.0
    )

    model_config = ConfigDict(populate_by_name=True)

    @model_validator(mode="after")
    def _validate_tls(self) -> "Settings":
        if self.qdrant_mode == "rest" and self.qdrant_tls and not self.qdrant_rest_url.startswith("https://"):
            raise ValueError("QDRANT_TLS=true requires HTTPS; unable to construct secure REST URL.")
        if self.rerank_top_k > self.rerank_ann_k:
            raise ValueError("RERANK_TOP_K cannot exceed RERANK_ANN_K.")
        return self

    @property
    def qdrant_rest_url(self) -> str:
        scheme = "https" if self.qdrant_tls else "http"
        return f"{scheme}://{self.qdrant_host}:{self.qdrant_http_port}"

    @property
    def qdrant_is_grpc(self) -> bool:
        return self.qdrant_mode == "grpc"

    @property
    def rerank_enabled(self) -> bool:
        return self.rerank_provider != "none"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    load_dotenv(_ENV_PATH, override=False)
    prepared = _prepare_environment(os.environ)
    try:
        return Settings(**prepared)
    except Exception as exc:  # pragma: no cover - initialization failure
        LOGGER.error("Failed to load settings: %s", exc, exc_info=True)
        raise


def validate_qdrant_config(settings: Settings | None = None) -> None:
    """Validate Qdrant-specific configuration."""
    settings = settings or get_settings()
    errors: list[str] = []

    if settings.qdrant_mode == "rest":
        if settings.qdrant_http_port is None:
            errors.append("REST mode requires QDRANT_HTTP_PORT.")
    else:
        if settings.qdrant_grpc_port is None:
            errors.append("gRPC mode requires QDRANT_GRPC_PORT.")

    if settings.qdrant_tls and settings.qdrant_mode == "grpc":
        warnings.warn(
            "QDRANT_TLS=true with gRPC mode assumes the server exposes TLS-enabled gRPC port.",
            RuntimeWarning,
            stacklevel=2,
        )

    if errors:
        raise ValueError(" | ".join(errors))
