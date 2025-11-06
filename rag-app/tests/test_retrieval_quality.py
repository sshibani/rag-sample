from __future__ import annotations

from retrieval.hybrid import merge_results


def test_merge_results_prefers_higher_ranks() -> None:
    result_a = [
        {"id": "a", "text": "", "score": 0.9, "metadata": {}},
        {"id": "b", "text": "", "score": 0.5, "metadata": {}},
    ]
    result_b = [
        {"id": "c", "text": "", "score": 0.8, "metadata": {}},
        {"id": "a", "text": "", "score": 0.3, "metadata": {}},
    ]
    merged = merge_results([result_a, result_b], top_k=2)
    ids = [chunk["id"] for chunk in merged]
    assert ids[0] == "a"
    assert len(merged) == 2
