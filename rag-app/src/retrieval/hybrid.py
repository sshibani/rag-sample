from __future__ import annotations

from typing import Iterable, List, Sequence

from retrieval.retriever import RetrievedChunk


def merge_results(results: Sequence[Iterable[RetrievedChunk]], *, top_k: int) -> List[RetrievedChunk]:
    """Merge ranked lists by reciprocal rank fusion."""
    scores: dict[str, RetrievedChunk] = {}
    fusion_scores: dict[str, float] = {}
    for result_list in results:
        for rank, chunk in enumerate(result_list, start=1):
            cid = chunk["id"]
            scores[cid] = chunk
            fusion_scores[cid] = fusion_scores.get(cid, 0.0) + 1.0 / (rank + 60)
    ranked_ids = sorted(fusion_scores, key=fusion_scores.get, reverse=True)
    merged: List[RetrievedChunk] = [scores[cid] for cid in ranked_ids[:top_k]]
    return merged
