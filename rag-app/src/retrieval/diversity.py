"""
Diversity filtering for retrieval results using Maximal Marginal Relevance (MMR).

This module implements various diversity strategies to reduce redundancy in retrieved
chunks while maintaining relevance:
- Document-level diversity: Cap chunks per document (fast)
- Semantic diversity: MMR with embedding similarity (accurate)
- Temporal diversity: Mix recent and historical content (time-aware)
- Hybrid: Combine multiple strategies (recommended)
"""

from __future__ import annotations

import time
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Literal, Optional, Sequence

import numpy as np

from retrieval.retriever import RetrievedChunk
from utils.logging import get_logger

LOGGER = get_logger("diversity")

# Small epsilon to avoid division by zero in similarity calculations
EPSILON = 1e-10


def cosine_similarity(vec1: np.ndarray, vec2: np.ndarray) -> float:
    """
    Compute cosine similarity between two vectors.

    Args:
        vec1: First vector
        vec2: Second vector

    Returns:
        Cosine similarity in range [-1, 1]
    """
    norm1 = np.linalg.norm(vec1)
    norm2 = np.linalg.norm(vec2)

    if norm1 < EPSILON or norm2 < EPSILON:
        return 0.0

    return float(np.dot(vec1, vec2) / (norm1 * norm2))


def batch_cosine_similarity(query_vec: np.ndarray, candidate_vecs: np.ndarray) -> np.ndarray:
    """
    Compute cosine similarity between a query vector and multiple candidate vectors.

    Args:
        query_vec: Query vector of shape (D,)
        candidate_vecs: Candidate vectors of shape (N, D)

    Returns:
        Array of similarities of shape (N,)
    """
    # Normalize query vector
    query_norm = np.linalg.norm(query_vec)
    if query_norm < EPSILON:
        return np.zeros(len(candidate_vecs))

    query_normalized = query_vec / query_norm

    # Normalize candidate vectors
    candidate_norms = np.linalg.norm(candidate_vecs, axis=1, keepdims=True)
    candidate_norms = np.where(candidate_norms < EPSILON, 1.0, candidate_norms)
    candidates_normalized = candidate_vecs / candidate_norms

    # Compute dot products
    similarities = np.dot(candidates_normalized, query_normalized)

    return similarities


def mmr_rerank(
    query_embedding: List[float] | np.ndarray,
    chunks: List[RetrievedChunk],
    lambda_param: float = 0.7,
    top_k: Optional[int] = None,
) -> List[RetrievedChunk]:
    """
    Rerank chunks using Maximal Marginal Relevance (MMR).

    MMR balances relevance and diversity using the formula:
        MMR(d) = λ · sim(q, d) - (1-λ) · max(sim(d, d_i)) for d_i in selected

    Args:
        query_embedding: Query embedding vector
        chunks: List of retrieved chunks with embeddings
        lambda_param: Trade-off parameter between relevance (1.0) and diversity (0.0)
        top_k: Number of chunks to return (default: return all)

    Returns:
        Reranked list of chunks with reduced redundancy
    """
    if not chunks:
        return []

    if lambda_param < 0.0 or lambda_param > 1.0:
        LOGGER.warning("lambda_param %.2f out of range [0, 1], clipping", lambda_param)
        lambda_param = max(0.0, min(1.0, lambda_param))

    # Handle top_k
    target_k = top_k if top_k is not None else len(chunks)
    target_k = min(target_k, len(chunks))

    # Convert query embedding to numpy array
    query_vec = np.array(query_embedding, dtype=np.float32)

    # Extract embeddings from chunks (if available)
    # Chunks from retrieval may not have embeddings embedded, so we'll compute relevance from scores
    # For semantic MMR, we need embeddings - check if available
    has_embeddings = False
    chunk_embeddings: List[Optional[np.ndarray]] = []

    for chunk in chunks:
        metadata = chunk.get("metadata", {})
        embedding = metadata.get("embedding")
        if embedding is not None:
            chunk_embeddings.append(np.array(embedding, dtype=np.float32))
            has_embeddings = True
        else:
            # No embedding available, will use score-based relevance
            chunk_embeddings.append(None)

    if not has_embeddings:
        # Fall back to score-based ordering if no embeddings available
        LOGGER.warning("No embeddings found in chunks, falling back to score-based ordering")
        return chunks[:target_k]

    # Compute query-document similarities (relevance scores)
    # If embeddings not available for a chunk, use its retrieval score
    relevance_scores_list: List[float] = []
    for i, chunk in enumerate(chunks):
        emb = chunk_embeddings[i]
        if emb is not None:
            sim = cosine_similarity(query_vec, emb)
            relevance_scores_list.append(sim)
        else:
            # Use normalized retrieval score as proxy
            relevance_scores_list.append(chunk.get("score", 0.0))

    relevance_scores = np.array(relevance_scores_list, dtype=np.float32)

    # MMR greedy selection
    selected_indices: List[int] = []
    remaining_indices = list(range(len(chunks)))

    while len(selected_indices) < target_k and remaining_indices:
        mmr_scores = []

        for idx in remaining_indices:
            # Relevance term
            relevance = relevance_scores[idx]

            # Diversity term (max similarity to already selected)
            emb_idx = chunk_embeddings[idx]
            if selected_indices and emb_idx is not None:
                max_sim = max(
                    cosine_similarity(emb_idx, emb_sel)
                    for sel_idx in selected_indices
                    if (emb_sel := chunk_embeddings[sel_idx]) is not None
                )
            else:
                max_sim = 0.0

            # MMR score
            mmr = lambda_param * relevance - (1.0 - lambda_param) * max_sim
            mmr_scores.append((idx, mmr))

        # Select highest MMR score
        best_idx, best_score = max(mmr_scores, key=lambda x: x[1])
        selected_indices.append(best_idx)
        remaining_indices.remove(best_idx)

    # Return selected chunks in MMR order
    return [chunks[idx] for idx in selected_indices]


def apply_document_diversity(
    chunks: List[RetrievedChunk],
    max_per_doc: int,
) -> List[RetrievedChunk]:
    """
    Apply document-level diversity by capping chunks per document.

    This is a fast diversity strategy that limits redundancy by restricting
    the number of chunks from the same document.

    Args:
        chunks: List of retrieved chunks
        max_per_doc: Maximum chunks per document (0 = no limit)

    Returns:
        Filtered list of chunks with per-document limit applied
    """
    if max_per_doc <= 0:
        return chunks

    doc_counts: Dict[str, int] = defaultdict(int)
    filtered: List[RetrievedChunk] = []

    for chunk in chunks:
        metadata = chunk.get("metadata", {})
        doc_id = str(
            metadata.get("doc_id")
            or metadata.get("document_id")
            or metadata.get("source")
            or chunk.get("id", "unknown")
        )

        if doc_counts[doc_id] >= max_per_doc:
            continue

        doc_counts[doc_id] += 1
        filtered.append(chunk)

    LOGGER.debug(
        "Document diversity: %d → %d chunks (max_per_doc=%d, unique_docs=%d)",
        len(chunks),
        len(filtered),
        max_per_doc,
        len(doc_counts),
    )

    return filtered


def apply_temporal_diversity(
    chunks: List[RetrievedChunk],
    recent_days: int = 30,
    mix_ratio: float = 0.5,
) -> List[RetrievedChunk]:
    """
    Apply temporal diversity by mixing recent and historical content.

    This strategy ensures a balanced mix of recent and older documents,
    preventing temporal bias in results.

    Args:
        chunks: List of retrieved chunks
        recent_days: Cutoff for "recent" content (default: 30 days)
        mix_ratio: Ratio of recent to total (default: 0.5 = 50/50 mix)

    Returns:
        List of chunks with temporal diversity applied
    """
    if not chunks:
        return []

    # Compute cutoff timestamp
    cutoff = datetime.now(timezone.utc) - timedelta(days=recent_days)

    # Split into recent and historical
    recent: List[RetrievedChunk] = []
    historical: List[RetrievedChunk] = []

    for chunk in chunks:
        metadata = chunk.get("metadata", {})
        timestamp_str = metadata.get("modified_at") or metadata.get("ingest_time")

        if timestamp_str:
            try:
                timestamp = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                if timestamp > cutoff:
                    recent.append(chunk)
                else:
                    historical.append(chunk)
            except (ValueError, AttributeError):
                # If parsing fails, treat as historical
                historical.append(chunk)
        else:
            # No timestamp, treat as historical
            historical.append(chunk)

    # Calculate target counts
    total = len(chunks)
    target_recent = int(total * mix_ratio)
    target_historical = total - target_recent

    # Interleave recent and historical
    selected: List[RetrievedChunk] = []
    selected.extend(recent[:target_recent])
    selected.extend(historical[:target_historical])

    LOGGER.debug(
        "Temporal diversity: %d recent + %d historical = %d total (ratio=%.2f)",
        len(recent[:target_recent]),
        len(historical[:target_historical]),
        len(selected),
        mix_ratio,
    )

    return selected


def apply_diversity(
    chunks: List[RetrievedChunk],
    query_embedding: Optional[List[float] | np.ndarray] = None,
    mode: Literal["document", "semantic", "temporal", "hybrid"] = "hybrid",
    lambda_param: float = 0.7,
    max_per_doc: int = 2,
    temporal_enabled: bool = False,
    temporal_recent_days: int = 30,
    temporal_mix_ratio: float = 0.5,
) -> List[RetrievedChunk]:
    """
    Apply diversity filtering to retrieved chunks using the specified mode.

    Args:
        chunks: List of retrieved chunks
        query_embedding: Query embedding vector (required for semantic/hybrid modes)
        mode: Diversity mode to apply
        lambda_param: MMR trade-off parameter (relevance vs diversity)
        max_per_doc: Max chunks per document (for document/hybrid modes)
        temporal_enabled: Enable temporal diversity (for temporal/hybrid modes)
        temporal_recent_days: Cutoff for recent content
        temporal_mix_ratio: Ratio of recent to total content

    Returns:
        Filtered and reranked list of chunks with diversity applied
    """
    if not chunks:
        return []

    start_time = time.perf_counter()

    if mode == "document":
        # Fast document-level diversity
        result = apply_document_diversity(chunks, max_per_doc)

    elif mode == "semantic":
        # Semantic MMR with embeddings
        if query_embedding is None:
            LOGGER.warning("Semantic mode requires query_embedding, falling back to document mode")
            result = apply_document_diversity(chunks, max_per_doc)
        else:
            result = mmr_rerank(query_embedding, chunks, lambda_param)

    elif mode == "temporal":
        # Temporal diversity
        if temporal_enabled:
            result = apply_temporal_diversity(chunks, temporal_recent_days, temporal_mix_ratio)
        else:
            LOGGER.warning("Temporal mode requires temporal_enabled=True, returning original chunks")
            result = chunks

    elif mode == "hybrid":
        # Hybrid: document-level first, then semantic MMR
        filtered = apply_document_diversity(chunks, max_per_doc)

        if query_embedding is not None and len(filtered) > 1:
            result = mmr_rerank(query_embedding, filtered, lambda_param)
        else:
            result = filtered

        # Optionally apply temporal diversity
        if temporal_enabled:
            result = apply_temporal_diversity(result, temporal_recent_days, temporal_mix_ratio)

    else:
        LOGGER.warning("Unknown diversity mode: %s, returning original chunks", mode)
        result = chunks

    elapsed_ms = (time.perf_counter() - start_time) * 1000

    LOGGER.info(
        "Diversity filtering: %d → %d chunks (mode=%s, latency=%.2fms)",
        len(chunks),
        len(result),
        mode,
        elapsed_ms,
    )

    return result


def compute_diversity_metrics(chunks: Sequence[RetrievedChunk]) -> Dict[str, Any]:
    """
    Compute diversity metrics for a set of chunks.

    Metrics include:
    - Unique document count
    - Document distribution (chunks per doc)
    - Average pairwise similarity (if embeddings available)
    - Redundancy rate (% of chunks with >0.9 similarity)

    Args:
        chunks: List of retrieved chunks

    Returns:
        Dictionary of diversity metrics
    """
    if not chunks:
        return {
            "unique_docs": 0,
            "doc_distribution": {},
            "avg_pairwise_similarity": None,
            "redundancy_rate": None,
        }

    # Count unique documents
    doc_counts: Dict[str, int] = defaultdict(int)
    for chunk in chunks:
        metadata = chunk.get("metadata", {})
        doc_id = str(
            metadata.get("doc_id")
            or metadata.get("document_id")
            or metadata.get("source")
            or chunk.get("id", "unknown")
        )
        doc_counts[doc_id] += 1

    # Check if embeddings are available
    embeddings = []
    for chunk in chunks:
        metadata = chunk.get("metadata", {})
        embedding = metadata.get("embedding")
        if embedding is not None:
            embeddings.append(np.array(embedding, dtype=np.float32))

    avg_similarity = None
    redundancy_rate = None

    if len(embeddings) >= 2:
        # Compute pairwise similarities
        similarities = []
        redundant_count = 0

        for i in range(len(embeddings)):
            for j in range(i + 1, len(embeddings)):
                sim = cosine_similarity(embeddings[i], embeddings[j])
                similarities.append(sim)
                if sim > 0.9:
                    redundant_count += 1

        avg_similarity = float(np.mean(similarities)) if similarities else 0.0
        redundancy_rate = redundant_count / len(similarities) if similarities else 0.0

    return {
        "unique_docs": len(doc_counts),
        "doc_distribution": dict(doc_counts),
        "avg_pairwise_similarity": avg_similarity,
        "redundancy_rate": redundancy_rate,
    }


__all__ = [
    "apply_diversity",
    "mmr_rerank",
    "apply_document_diversity",
    "apply_temporal_diversity",
    "compute_diversity_metrics",
]
