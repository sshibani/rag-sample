from __future__ import annotations

import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Sequence

from config.settings import Settings, get_settings
from embeddings.base import Embeddings
from embeddings.openai_embedder import OpenAIEmbedder
from llm.base import LLM
from llm.mistral_llm import MistralLLM
from llm.openai_llm import OpenAILLM
from pipeline.errors import QueryPipelineError
from prompting.builders import build_messages
from query_classification.router import QueryRouter
from query_classification.types import QueryType
from retrieval.fusion import reciprocal_rank_fusion, simple_score_fusion
from retrieval.graph_retriever import GraphRetriever
from retrieval.reranker import (
    RerankError,
    RerankTimeout,
    build_reranker,
    score_with_timeout,
    truncate_passage,
)
from retrieval.retriever import RetrievedChunk, Retriever
from retrieval.sparse import BM25Retriever
from utils.logging import get_logger
from vectorstore.errors import VectorStoreConnectionError, VectorStoreError
from vectorstore.qdrant_store import QdrantVectorStore

LOGGER = get_logger("query")


def _instantiate_embeddings(provider: str) -> Embeddings:
    if provider == "openai":
        return OpenAIEmbedder()
    if provider in {"hf", "huggingface"}:
        from embeddings.hf_embedder import HuggingFaceEmbedder

        return HuggingFaceEmbedder()
    raise ValueError(f"Unsupported embedding provider: {provider}")


def _instantiate_llm(provider: str) -> LLM:
    if provider == "openai":
        return OpenAILLM()
    if provider == "mistral":
        return MistralLLM()
    raise ValueError(f"Unsupported LLM provider: {provider}")


def _build_filters_with_recency(
    base_filters: Dict[str, Any] | None,
    recency_days: int | None,
) -> Dict[str, Any] | None:
    """
    Build Qdrant filters with optional recency constraint.

    Args:
        base_filters: User-provided base filters
        recency_days: If provided, adds filter for documents modified within last N days

    Returns:
        Combined filter dict for Qdrant, or None if no filters
    """
    if not recency_days and not base_filters:
        return None

    # Start with base filters or empty dict
    combined = dict(base_filters) if base_filters else {}

    # Add recency filter if provided
    if recency_days:
        cutoff_timestamp = datetime.now(timezone.utc) - timedelta(days=recency_days)
        cutoff_iso = cutoff_timestamp.isoformat()

        # If base_filters already has a 'must' clause, extend it
        if "must" in combined:
            if not isinstance(combined["must"], list):
                combined["must"] = [combined["must"]]
            combined["must"].append(
                {
                    "key": "modified_at",
                    "range": {"gte": cutoff_iso},
                }
            )
        else:
            # Otherwise, create a 'must' clause
            combined["must"] = [
                {
                    "key": "modified_at",
                    "range": {"gte": cutoff_iso},
                }
            ]

    return combined


def run_query_pipeline(
    question: str,
    *,
    top_k: int | None = None,
    filters: Dict[str, Any] | None = None,
    recency_days: int | None = None,
    embedding_provider: str | None = None,
    llm_provider: str | None = None,
    session_id: str | None = None,  # noqa: ARG001 - reserved for future use
    enable_classification: bool = True,
    override_query_type: str | None = None,
) -> Dict[str, object]:
    settings = get_settings()

    # Query classification and routing
    classification_metadata: Dict[str, Any] = {}
    routing_top_k = top_k or settings.default_top_k
    routing_ann_k = routing_top_k
    routing_diversity = settings.rerank_diversity_per_doc

    if settings.query_classification_enabled and enable_classification:
        try:
            router = QueryRouter(
                confidence_threshold=settings.classifier_confidence_threshold,
                entity_extraction_enabled=settings.entity_extraction_enabled,
                entity_expansion_dict_path=settings.entity_expansion_dict_path,
            )

            # Override query type if provided
            if override_query_type:
                try:
                    query_type = QueryType(override_query_type.lower())
                    from query_classification.routing import get_routing_strategy

                    classification_result = None
                    strategy = get_routing_strategy(query_type)
                    LOGGER.info("Using manual query type override: %s", query_type.value)
                except ValueError:
                    LOGGER.warning("Invalid query type override: %s, using classification", override_query_type)
                    classification_result, strategy = router.classify_and_route(question)
            else:
                classification_result, strategy = router.classify_and_route(question)

            # Apply routing strategy
            if top_k is None:  # Only override if not explicitly provided by user
                routing_top_k = strategy.top_k
            routing_ann_k = strategy.ann_k
            routing_diversity = strategy.diversity_per_doc

            # Store classification metadata
            if classification_result:
                classification_metadata = {
                    "query_type": classification_result.query_type.value,
                    "classification_confidence": classification_result.confidence,
                    "entities_detected": classification_result.entities,
                }
                if settings.debug:
                    classification_metadata["routing_strategy"] = strategy.to_dict()

            LOGGER.info(
                "Query classification: type=%s, top_k=%d, ann_k=%d, diversity=%d",
                classification_metadata.get("query_type", "unknown"),
                routing_top_k,
                routing_ann_k,
                routing_diversity,
            )
        except (ValueError, RuntimeError, ImportError) as exc:
            LOGGER.warning("Query classification failed, using defaults: %s", exc, exc_info=True)

    top_k_target = routing_top_k

    # Build combined filters (user filters + recency)
    combined_filters = _build_filters_with_recency(filters, recency_days)

    vector_store = QdrantVectorStore()
    embeddings = _instantiate_embeddings(embedding_provider or settings.embedding_provider)

    ann_k = routing_ann_k
    if settings.rerank_enabled:
        ann_k = max(routing_ann_k, settings.rerank_ann_k)

    retriever = Retriever(
        embeddings=embeddings,
        vector_store=vector_store,
        top_k=ann_k,
    )
    ann_start = time.perf_counter()

    # Perform hybrid retrieval if enabled
    if settings.hybrid_enabled:
        try:
            # Dense retrieval
            dense_chunks = retriever.retrieve(question, filters=combined_filters, limit=ann_k)
            dense_latency_ms = round((time.perf_counter() - ann_start) * 1000, 2)

            # Sparse retrieval (BM25)
            sparse_start = time.perf_counter()
            bm25_retriever = BM25Retriever(vector_store=vector_store, index_path=settings.bm25_index_path)

            # Try to load existing index, or build if needed
            try:
                bm25_retriever.load_index()
            except FileNotFoundError:
                LOGGER.warning("BM25 index not found, building from collection...")
                bm25_retriever.build_index()
                bm25_retriever.save_index()

            sparse_chunks = bm25_retriever.search(question, top_k=settings.hybrid_sparse_top_k)
            sparse_latency_ms = round((time.perf_counter() - sparse_start) * 1000, 2)

            # Fuse results
            fusion_start = time.perf_counter()
            if settings.hybrid_fusion_method == "rrf":
                chunks = reciprocal_rank_fusion(
                    dense_chunks,
                    sparse_chunks,
                    k=settings.hybrid_rrf_k,
                    dense_weight=settings.hybrid_dense_weight,
                    sparse_weight=settings.hybrid_sparse_weight,
                )
            else:  # score fusion
                chunks = simple_score_fusion(
                    dense_chunks,
                    sparse_chunks,
                    dense_weight=settings.hybrid_dense_weight,
                    sparse_weight=settings.hybrid_sparse_weight,
                )
            fusion_latency_ms = round((time.perf_counter() - fusion_start) * 1000, 2)
            ann_latency_ms = dense_latency_ms + sparse_latency_ms + fusion_latency_ms

            LOGGER.info(
                "Hybrid retrieval: %d dense + %d sparse → %d fused (dense=%dms, sparse=%dms, fusion=%dms)",
                len(dense_chunks),
                len(sparse_chunks),
                len(chunks),
                dense_latency_ms,
                sparse_latency_ms,
                fusion_latency_ms,
            )
        except Exception as exc:
            LOGGER.warning("Hybrid retrieval failed, falling back to dense-only: %s", exc)
            # Fall back to dense-only retrieval
            try:
                chunks = retriever.retrieve(question, filters=combined_filters, limit=ann_k)
                ann_latency_ms = round((time.perf_counter() - ann_start) * 1000, 2)
            except (VectorStoreConnectionError, VectorStoreError) as exc:
                raise QueryPipelineError(f"Failed to retrieve context: {exc}") from exc
    else:
        # Dense-only retrieval
        try:
            chunks = retriever.retrieve(question, filters=combined_filters, limit=ann_k)
        except (VectorStoreConnectionError, VectorStoreError) as exc:
            raise QueryPipelineError(f"Failed to retrieve context: {exc}") from exc
        ann_latency_ms = round((time.perf_counter() - ann_start) * 1000, 2)

    LOGGER.info("Retrieved %d chunks (limit=%d)", len(chunks), ann_k)

    # Graph-based retrieval enhancement (if enabled)
    graph_metadata: Dict[str, Any] = {}
    if settings.graph_retrieval_enabled and settings.neo4j_enabled:
        try:
            graph_start = time.perf_counter()
            graph_retriever = GraphRetriever(
                max_depth=settings.graph_traversal_depth,
                max_entities=settings.graph_max_entities,
            )
            graph_chunks = graph_retriever.retrieve(
                question, limit=settings.graph_retrieval_top_k
            )

            if graph_chunks:
                # Convert graph chunks to dict format for fusion
                graph_chunk_dicts = [
                    {
                        "id": gc.id,
                        "text": gc.text,
                        "score": gc.score,
                        "metadata": gc.metadata,
                    }
                    for gc in graph_chunks
                ]

                # Fuse vector results with graph results
                chunks_before_fusion = len(chunks)
                chunks = reciprocal_rank_fusion(
                    chunks,
                    graph_chunk_dicts,
                    k=settings.hybrid_rrf_k,
                    dense_weight=settings.vector_retrieval_weight,
                    sparse_weight=settings.graph_retrieval_weight,
                )

                graph_latency_ms = round((time.perf_counter() - graph_start) * 1000, 2)
                graph_metadata = {
                    "enabled": True,
                    "entities_found": list(
                        {
                            ent
                            for gc in graph_chunks
                            for ent in gc.metadata.get("graph_entities", [])
                        }
                    ),
                    "graph_chunks_retrieved": len(graph_chunks),
                    "vector_chunks": chunks_before_fusion,
                    "fused_chunks": len(chunks),
                    "latency_ms": graph_latency_ms,
                }

                LOGGER.info(
                    "Graph retrieval: %d graph + %d vector → %d fused (latency=%.2fms)",
                    len(graph_chunks),
                    chunks_before_fusion,
                    len(chunks),
                    graph_latency_ms,
                )
            else:
                graph_metadata = {"enabled": True, "entities_found": [], "graph_chunks_retrieved": 0}
                LOGGER.debug("Graph retrieval returned no results")

        except Exception as exc:
            LOGGER.warning("Graph retrieval failed (non-fatal): %s", exc)
            graph_metadata = {"enabled": True, "error": str(exc)}

    # Apply diversity filtering if enabled (MMR)
    diversity_metadata: Dict[str, Any] = {}
    if settings.mmr_enabled and chunks:
        from retrieval.diversity import apply_diversity

        chunks_before = len(chunks)
        diversity_start = time.perf_counter()

        # Get query embedding (reuse from retriever - need to re-embed)
        query_embedding = embeddings.embed_texts([question])[0]

        # Store embeddings in chunk metadata for MMR
        # Note: Qdrant doesn't return embeddings by default, so we need to handle this
        # For now, MMR will work without embeddings using document-level diversity

        chunks = apply_diversity(
            chunks=chunks,
            query_embedding=query_embedding,
            mode=settings.diversity_mode,
            lambda_param=settings.mmr_lambda,
            max_per_doc=settings.diversity_per_doc,
            temporal_enabled=settings.diversity_temporal_enabled,
            temporal_recent_days=settings.diversity_temporal_recent_days,
        )

        diversity_latency_ms = round((time.perf_counter() - diversity_start) * 1000, 2)
        diversity_metadata = {
            "mode": settings.diversity_mode,
            "lambda": settings.mmr_lambda,
            "original_count": chunks_before,
            "after_diversity": len(chunks),
            "latency_ms": diversity_latency_ms,
        }

        LOGGER.info(
            "Diversity filtering: %d → %d chunks (mode=%s, lambda=%.2f, latency=%.2fms)",
            chunks_before,
            len(chunks),
            settings.diversity_mode,
            settings.mmr_lambda,
            diversity_latency_ms,
        )

    metrics: Dict[str, Any] = {
        "ann_k": len(chunks),
        "ann_latency_ms": ann_latency_ms,
        "rerank_provider": settings.rerank_provider,
        "rerank_enabled": False,
        "skipped_reason": None,
    }

    # Add diversity metrics
    if diversity_metadata:
        metrics["diversity"] = diversity_metadata

    rerank_scores: Dict[str, float] | None = None
    if settings.rerank_enabled:
        final_target = min(top_k_target, settings.rerank_top_k)
        chunks, rerank_scores, rerank_info = _run_rerank(
            question,
            chunks,
            settings=settings,
            final_target=final_target,
            fallback_target=top_k_target,
            diversity_per_doc=routing_diversity,
        )
        metrics.update(rerank_info)
    else:
        chunks = chunks[: min(top_k_target, len(chunks))]
        metrics["skipped_reason"] = "provider_none"

    metrics["final_k"] = len(chunks)
    LOGGER.info(
        "Query metrics: rerank_enabled=%s provider=%s ann_k=%s final_k=%s ann_latency_ms=%.2f rerank_latency_ms=%s skipped=%s",
        metrics.get("rerank_enabled"),
        metrics.get("rerank_provider"),
        metrics.get("ann_k"),
        metrics.get("final_k"),
        metrics.get("ann_latency_ms"),
        metrics.get("rerank_latency_ms"),
        metrics.get("skipped_reason"),
    )

    if rerank_scores:
        for chunk in chunks:
            score = rerank_scores.get(chunk["id"])
            if score is not None:
                chunk.setdefault("metadata", {})["rerank_score"] = score

    if settings.debug and chunks:
        debug_payload = {k: v for k, v in metrics.items() if k not in {"ann_k", "ann_latency_ms"}}
        if rerank_scores:
            debug_payload["top_scores"] = sorted(rerank_scores.values(), reverse=True)[:3]
        chunks[0].setdefault("metadata", {})["rerank_debug"] = debug_payload

    llm = _instantiate_llm(llm_provider or settings.llm_provider)
    messages = build_messages(question, chunks)
    LOGGER.info("Generating answer using %s", llm.__class__.__name__)
    try:
        answer = llm.generate(messages)
    except Exception as exc:
        LOGGER.exception("LLM generation failed")
        raise QueryPipelineError(f"Failed to generate answer: {exc}") from exc

    citations = _build_citations(chunks)
    response = {
        "answer": answer,
        "citations": citations,
        "snippets": chunks,
        "classification_metadata": classification_metadata,
    }

    # Add graph retrieval metadata
    if graph_metadata:
        response["graph_metadata"] = graph_metadata

    # Add diversity metadata in debug mode
    if settings.debug and diversity_metadata:
        response["diversity_metadata"] = diversity_metadata

    return response


def _run_rerank(
    question: str,
    chunks: List[RetrievedChunk],
    *,
    settings: Settings,
    final_target: int,
    fallback_target: int,
    diversity_per_doc: int | None = None,
) -> tuple[List[RetrievedChunk], Dict[str, float], Dict[str, Any]]:
    metrics: Dict[str, Any] = {
        "rerank_enabled": False,
        "rerank_latency_ms": None,
        "skipped_reason": None,
    }
    if not chunks:
        return chunks, {}, metrics

    # Check query length
    if _count_query_tokens(question) < settings.rerank_min_query_tokens:
        metrics["skipped_reason"] = "short_query"
        return chunks[: min(fallback_target, len(chunks))], {}, metrics

    # Check score dispersion - skip rerank if scores are too similar
    score_stddev = _calculate_score_stddev(chunks)
    if score_stddev < settings.rerank_score_stddev_threshold:
        metrics["skipped_reason"] = "low_score_dispersion"
        metrics["score_stddev"] = round(score_stddev, 4)
        LOGGER.info(
            "Skipping rerank: score stddev %.4f < threshold %.4f",
            score_stddev,
            settings.rerank_score_stddev_threshold,
        )
        return chunks[: min(fallback_target, len(chunks))], {}, metrics

    try:
        reranker = build_reranker(settings)
    except NotImplementedError as exc:
        metrics["skipped_reason"] = f"not_implemented:{settings.rerank_provider}"
        LOGGER.warning("%s. Falling back to ANN ordering.", exc)
        return chunks[: min(fallback_target, len(chunks))], {}, metrics
    except RerankError as exc:
        metrics["skipped_reason"] = "init_error"
        LOGGER.error("Failed to initialize reranker (%s): %s", settings.rerank_provider, exc)
        return chunks[: min(fallback_target, len(chunks))], {}, metrics

    truncated_texts = [
        truncate_passage(chunk["text"], settings.rerank_max_chars_per_chunk) for chunk in chunks
    ]
    scores: List[float] = []
    start = time.perf_counter()
    total_timeout = settings.rerank_timeout_ms / 1000.0

    try:
        for idx in range(0, len(truncated_texts), settings.rerank_batch_size):
            elapsed = time.perf_counter() - start
            remaining = total_timeout - elapsed
            if remaining <= 0:
                raise RerankTimeout(f"Reranking timed out after {settings.rerank_timeout_ms}ms")
            batch = truncated_texts[idx : idx + settings.rerank_batch_size]
            batch_scores = score_with_timeout(
                reranker,
                question,
                batch,
                timeout_seconds=remaining,
            )
            if len(batch_scores) != len(batch):
                raise RerankError(
                    f"Reranker returned {len(batch_scores)} scores for batch of size {len(batch)}."
                )
            scores.extend(float(score) for score in batch_scores)
    except RerankTimeout as exc:
        metrics["skipped_reason"] = "timeout"
        LOGGER.warning("Rerank timed out: %s. Falling back to ANN ordering.", exc)
        return chunks[: min(fallback_target, len(chunks))], {}, metrics
    except RerankError as exc:
        metrics["skipped_reason"] = "error"
        LOGGER.error("Rerank failed: %s. Falling back to ANN ordering.", exc)
        return chunks[: min(fallback_target, len(chunks))], {}, metrics
    except Exception as exc:  # pragma: no cover - unexpected
        metrics["skipped_reason"] = "exception"
        LOGGER.exception("Unexpected rerank error: %s", exc)
        return chunks[: min(fallback_target, len(chunks))], {}, metrics

    metrics["rerank_enabled"] = True
    metrics["rerank_latency_ms"] = round((time.perf_counter() - start) * 1000, 2)

    scored_chunks = list(zip(chunks, scores))
    scored_chunks.sort(key=lambda item: item[1], reverse=True)
    diversity_limit = diversity_per_doc if diversity_per_doc is not None else settings.rerank_diversity_per_doc
    scored_chunks = _apply_diversity(scored_chunks, diversity_limit)
    limit = min(final_target, len(scored_chunks))
    scored_chunks = scored_chunks[:limit]

    score_map = {chunk["id"]: float(score) for chunk, score in scored_chunks}
    final_chunks = [chunk for chunk, _ in scored_chunks]
    return final_chunks, score_map, metrics


def _apply_diversity(
    scored_chunks: Sequence[tuple[RetrievedChunk, float]],
    limit_per_doc: int,
) -> List[tuple[RetrievedChunk, float]]:
    if limit_per_doc <= 0:
        return list(scored_chunks)
    counts: Dict[str, int] = defaultdict(int)
    filtered: List[tuple[RetrievedChunk, float]] = []
    for chunk, score in scored_chunks:
        metadata = chunk.get("metadata", {})
        doc_id = str(
            metadata.get("doc_id")
            or metadata.get("document_id")
            or metadata.get("source")
            or chunk["id"]
        )
        if counts[doc_id] >= limit_per_doc:
            continue
        counts[doc_id] += 1
        filtered.append((chunk, score))
    return filtered


def _count_query_tokens(query: str) -> int:
    return len(query.strip().split())


def _calculate_score_stddev(chunks: List[RetrievedChunk]) -> float:
    """
    Calculate standard deviation of chunk scores.

    Args:
        chunks: List of retrieved chunks with scores

    Returns:
        Standard deviation of scores (0.0 if < 2 chunks)
    """
    if len(chunks) < 2:
        return 0.0

    scores = [chunk["score"] for chunk in chunks]
    mean = sum(scores) / len(scores)
    variance = sum((score - mean) ** 2 for score in scores) / len(scores)
    return variance ** 0.5


def _build_citations(chunks: Sequence[dict[str, object]]) -> List[dict[str, str]]:
    citations: List[dict[str, str]] = []
    for chunk in chunks:
        metadata = chunk.get("metadata", {})
        if not isinstance(metadata, dict):
            continue
        doc_id = str(metadata.get("doc_id", chunk.get("id", "unknown")))
        source = metadata.get("name") or metadata.get("source_path")
        citation: dict[str, str] = {"id": doc_id}
        if source:
            citation["source"] = str(source)
        citations.append(citation)
    return citations


__all__ = ["run_query_pipeline"]
