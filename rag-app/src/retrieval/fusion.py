"""Reciprocal Rank Fusion (RRF) for combining retrieval results."""

from __future__ import annotations

from typing import Dict, List

from retrieval.retriever import RetrievedChunk
from utils.logging import get_logger

LOGGER = get_logger("fusion")


def reciprocal_rank_fusion(
    dense_results: List[RetrievedChunk],
    sparse_results: List[RetrievedChunk],
    *,
    k: int = 60,
    dense_weight: float = 0.5,
    sparse_weight: float = 0.5,
) -> List[RetrievedChunk]:
    """
    Combine dense and sparse retrieval results using Reciprocal Rank Fusion.

    RRF Formula: score(d) = Σ_r (1 / (k + rank_r(d)))
    where r iterates over all retrieval methods (dense, sparse)

    Args:
        dense_results: Results from dense (vector) retrieval
        sparse_results: Results from sparse (BM25) retrieval
        k: RRF constant (typically 60)
        dense_weight: Weight for dense results (0-1)
        sparse_weight: Weight for sparse results (0-1)

    Returns:
        Fused and re-ranked results
    """
    # Normalize weights
    total_weight = dense_weight + sparse_weight
    dense_weight = dense_weight / total_weight
    sparse_weight = sparse_weight / total_weight

    # Build rank maps
    dense_ranks: Dict[str, int] = {chunk["id"]: rank + 1 for rank, chunk in enumerate(dense_results)}
    sparse_ranks: Dict[str, int] = {chunk["id"]: rank + 1 for rank, chunk in enumerate(sparse_results)}

    # Collect all unique document IDs
    all_ids = set(dense_ranks.keys()) | set(sparse_ranks.keys())

    # Compute RRF scores
    rrf_scores: Dict[str, float] = {}
    for doc_id in all_ids:
        dense_rank = dense_ranks.get(doc_id, float('inf'))
        sparse_rank = sparse_ranks.get(doc_id, float('inf'))

        # RRF formula with weights
        dense_score = dense_weight / (k + dense_rank) if dense_rank != float('inf') else 0.0
        sparse_score = sparse_weight / (k + sparse_rank) if sparse_rank != float('inf') else 0.0

        rrf_scores[doc_id] = dense_score + sparse_score

    # Build result map (use dense as primary source, fall back to sparse)
    result_map: Dict[str, RetrievedChunk] = {}
    for chunk in dense_results:
        result_map[chunk["id"]] = chunk
    for chunk in sparse_results:
        if chunk["id"] not in result_map:
            result_map[chunk["id"]] = chunk

    # Create fused results with RRF scores
    fused_results: List[RetrievedChunk] = []
    for doc_id, rrf_score in rrf_scores.items():
        if doc_id in result_map:
            chunk = result_map[doc_id].copy()
            # Store original scores in metadata
            if "metadata" not in chunk:
                chunk["metadata"] = {}
            chunk["metadata"]["fusion_score"] = rrf_score
            chunk["metadata"]["dense_rank"] = dense_ranks.get(doc_id, 0)
            chunk["metadata"]["sparse_rank"] = sparse_ranks.get(doc_id, 0)
            # Update score to RRF score
            chunk["score"] = rrf_score
            fused_results.append(chunk)

    # Sort by RRF score descending
    fused_results.sort(key=lambda x: x["score"], reverse=True)

    LOGGER.debug(
        "RRF fusion: %d dense + %d sparse → %d fused results",
        len(dense_results),
        len(sparse_results),
        len(fused_results),
    )

    return fused_results


def simple_score_fusion(
    dense_results: List[RetrievedChunk],
    sparse_results: List[RetrievedChunk],
    *,
    dense_weight: float = 0.7,
    sparse_weight: float = 0.3,
) -> List[RetrievedChunk]:
    """
    Simple score-based fusion (weighted average of normalized scores).

    Args:
        dense_results: Results from dense retrieval
        sparse_results: Results from sparse retrieval
        dense_weight: Weight for dense scores
        sparse_weight: Weight for sparse scores

    Returns:
        Fused and re-ranked results
    """
    # Normalize weights
    total_weight = dense_weight + sparse_weight
    dense_weight = dense_weight / total_weight
    sparse_weight = sparse_weight / total_weight

    # Normalize scores to [0, 1] range
    def normalize_scores(results: List[RetrievedChunk]) -> Dict[str, float]:
        if not results:
            return {}
        scores = [r["score"] for r in results]
        min_score = min(scores)
        max_score = max(scores)
        range_score = max_score - min_score if max_score > min_score else 1.0
        return {
            r["id"]: (r["score"] - min_score) / range_score
            for r in results
        }

    dense_norm = normalize_scores(dense_results)
    sparse_norm = normalize_scores(sparse_results)

    # Collect all unique document IDs
    all_ids = set(dense_norm.keys()) | set(sparse_norm.keys())

    # Compute weighted scores
    fusion_scores: Dict[str, float] = {}
    for doc_id in all_ids:
        dense_score = dense_norm.get(doc_id, 0.0)
        sparse_score = sparse_norm.get(doc_id, 0.0)
        fusion_scores[doc_id] = dense_weight * dense_score + sparse_weight * sparse_score

    # Build result map
    result_map: Dict[str, RetrievedChunk] = {}
    for chunk in dense_results:
        result_map[chunk["id"]] = chunk
    for chunk in sparse_results:
        if chunk["id"] not in result_map:
            result_map[chunk["id"]] = chunk

    # Create fused results
    fused_results: List[RetrievedChunk] = []
    for doc_id, fusion_score in fusion_scores.items():
        if doc_id in result_map:
            chunk = result_map[doc_id].copy()
            if "metadata" not in chunk:
                chunk["metadata"] = {}
            chunk["metadata"]["fusion_score"] = fusion_score
            chunk["metadata"]["dense_score_norm"] = dense_norm.get(doc_id, 0.0)
            chunk["metadata"]["sparse_score_norm"] = sparse_norm.get(doc_id, 0.0)
            chunk["score"] = fusion_score
            fused_results.append(chunk)

    # Sort by fusion score descending
    fused_results.sort(key=lambda x: x["score"], reverse=True)

    LOGGER.debug(
        "Score fusion: %d dense + %d sparse → %d fused results",
        len(dense_results),
        len(sparse_results),
        len(fused_results),
    )

    return fused_results


__all__ = ["reciprocal_rank_fusion", "simple_score_fusion"]
