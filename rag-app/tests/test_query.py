from __future__ import annotations

from typing import Dict, List

import pytest

from pipeline import query_pipeline


class DummyEmbedder:
    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        return [[1.0, 0.0, 0.0]]

    def dim(self) -> int:
        return 3


class DummyLLM:
    def generate(self, messages: List[dict[str, str]]) -> str:
        return "Answer referencing [doc:0]"


class DummyRetriever:
    def __init__(self, *args, **kwargs) -> None:
        pass

    def retrieve(self, query: str, *, filters=None, limit=None) -> List[Dict[str, object]]:  # noqa: ARG002
        return [
            {
                "id": "chunk-1",
                "text": "Sample chunk text explaining RAG.",
                "score": 0.9,
                "metadata": {"doc_id": "doc", "chunk_index": "0"},
            }
        ]


@pytest.fixture(autouse=True)
def patch_query(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(query_pipeline, "_instantiate_embeddings", lambda provider: DummyEmbedder())
    monkeypatch.setattr(query_pipeline, "_instantiate_llm", lambda provider: DummyLLM())
    monkeypatch.setattr(query_pipeline, "Retriever", DummyRetriever)
    monkeypatch.setattr(query_pipeline, "QdrantVectorStore", lambda: None)


def test_query_pipeline_returns_answer() -> None:
    result = query_pipeline.run_query_pipeline("What is RAG?")
    assert "RAG" in result["snippets"][0]["text"]
    assert result["answer"].startswith("Answer")


def test_query_pipeline_reranks_chunks(monkeypatch: pytest.MonkeyPatch) -> None:
    class MultiRetriever(DummyRetriever):
        def retrieve(self, query: str, *, filters=None, limit=None) -> List[Dict[str, object]]:  # noqa: ARG002
            return [
                {
                    "id": "chunk-a",
                    "text": "Alpha details",
                    "score": 0.1,
                    "metadata": {"doc_id": "doc-1"},
                },
                {
                    "id": "chunk-b",
                    "text": "Bravo insights",
                    "score": 0.4,
                    "metadata": {"doc_id": "doc-1"},
                },
                {
                    "id": "chunk-c",
                    "text": "Charlie context",
                    "score": 0.3,
                    "metadata": {"doc_id": "doc-2"},
                },
            ]

    class FakeReranker:
        provider = "test"

        def score(self, query: str, passages: List[str]) -> List[float]:  # noqa: ARG002
            return [0.1, 0.9, 0.6]

    class RerankSettings:
        embedding_provider = "openai"
        llm_provider = "openai"
        default_top_k = 2
        rerank_provider = "test"
        rerank_ann_k = 4
        rerank_top_k = 2
        rerank_batch_size = 10
        rerank_timeout_ms = 1500
        rerank_min_query_tokens = 0
        rerank_max_chars_per_chunk = 2000
        rerank_diversity_per_doc = 1
        rerank_score_stddev_threshold = 0.05
        debug = True
        hybrid_enabled = False
        rewrite_enabled = False
        query_classification_enabled = False
        mmr_enabled = False
        mmr_lambda = 0.7
        diversity_mode = "hybrid"
        diversity_per_doc = 2
        diversity_temporal_enabled = False
        diversity_temporal_recent_days = 30

        @property
        def rerank_enabled(self) -> bool:
            return True

    monkeypatch.setattr(query_pipeline, "get_settings", lambda: RerankSettings())
    monkeypatch.setattr(query_pipeline, "Retriever", MultiRetriever)
    monkeypatch.setattr(query_pipeline, "build_reranker", lambda settings: FakeReranker())

    result = query_pipeline.run_query_pipeline("Explain retrieval augmented generation in detail.")
    ids = [chunk["id"] for chunk in result["snippets"]]
    assert ids == ["chunk-b", "chunk-c"]
    assert result["snippets"][0]["metadata"]["rerank_score"] == pytest.approx(0.9)
    assert "rerank_debug" in result["snippets"][0]["metadata"]


def test_query_pipeline_rerank_timeout_falls_back(monkeypatch: pytest.MonkeyPatch) -> None:
    class MultiRetriever(DummyRetriever):
        def retrieve(self, query: str, *, filters=None, limit=None) -> List[Dict[str, object]]:  # noqa: ARG002
            return [
                {
                    "id": "chunk-a",
                    "text": "Alpha details",
                    "score": 0.9,
                    "metadata": {"doc_id": "doc-1"},
                },
                {
                    "id": "chunk-b",
                    "text": "Bravo insights",
                    "score": 0.8,
                    "metadata": {"doc_id": "doc-2"},
                },
            ]

    class RerankSettings:
        embedding_provider = "openai"
        llm_provider = "openai"
        default_top_k = 2
        rerank_provider = "test"
        rerank_ann_k = 4
        rerank_top_k = 2
        rerank_batch_size = 10
        rerank_timeout_ms = 200
        rerank_min_query_tokens = 0
        rerank_max_chars_per_chunk = 2000
        rerank_diversity_per_doc = 2
        rerank_score_stddev_threshold = 0.0  # Ensure reranking is attempted
        debug = True
        hybrid_enabled = False
        rewrite_enabled = False
        query_classification_enabled = False
        mmr_enabled = False
        mmr_lambda = 0.7
        diversity_mode = "hybrid"
        diversity_per_doc = 2
        diversity_temporal_enabled = False
        diversity_temporal_recent_days = 30

        @property
        def rerank_enabled(self) -> bool:
            return True

    class FakeReranker:
        provider = "test"

        def score(self, query: str, passages: List[str]) -> List[float]:  # noqa: ARG002
            return [0.5 for _ in passages]

    from retrieval.reranker import RerankTimeout

    monkeypatch.setattr(query_pipeline, "get_settings", lambda: RerankSettings())
    monkeypatch.setattr(query_pipeline, "Retriever", MultiRetriever)
    monkeypatch.setattr(query_pipeline, "build_reranker", lambda settings: FakeReranker())
    def _raise_timeout(*args, **kwargs):
        raise RerankTimeout("timeout")

    monkeypatch.setattr(query_pipeline, "score_with_timeout", _raise_timeout)

    result = query_pipeline.run_query_pipeline("Outline RAG.")
    ids = [chunk["id"] for chunk in result["snippets"]]
    assert ids == ["chunk-a", "chunk-b"]
    assert "rerank_score" not in result["snippets"][0]["metadata"]
    debug_info = result["snippets"][0]["metadata"].get("rerank_debug", {})
    assert debug_info.get("skipped_reason") == "timeout"
