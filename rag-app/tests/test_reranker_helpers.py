from __future__ import annotations

import time

import pytest

from retrieval.reranker import NoneReranker, RerankTimeout, score_with_timeout, truncate_passage


def test_none_reranker_returns_zeros() -> None:
    reranker = NoneReranker()
    assert reranker.score("query", ["a", "b"]) == [0.0, 0.0]


def test_truncate_passage_limits_length() -> None:
    text = "abcdef"
    assert truncate_passage(text, 3) == "abc"
    assert truncate_passage(text, 10) == text


def test_score_with_timeout_raises() -> None:
    class SlowReranker:
        provider = "slow"

        def score(self, query: str, passages):  # noqa: ARG002
            time.sleep(0.05)
            return [1.0]

    with pytest.raises(RerankTimeout):
        score_with_timeout(SlowReranker(), "query", ["passage"], timeout_seconds=0.01)
