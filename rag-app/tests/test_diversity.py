"""
Unit tests for diversity filtering and MMR reranking.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from retrieval.diversity import (
    apply_diversity,
    apply_document_diversity,
    apply_temporal_diversity,
    compute_diversity_metrics,
    cosine_similarity,
    mmr_rerank,
)
from retrieval.retriever import RetrievedChunk


def create_chunk(
    chunk_id: str,
    score: float,
    doc_id: str = "doc1",
    text: str = "Sample text",
    embedding: list[float] | None = None,
    modified_at: str | None = None,
) -> RetrievedChunk:
    """Helper to create a retrieved chunk for testing."""
    metadata = {
        "doc_id": doc_id,
        "text": text,
    }
    if embedding is not None:
        metadata["embedding"] = embedding
    if modified_at is not None:
        metadata["modified_at"] = modified_at

    return RetrievedChunk(
        id=chunk_id,
        text=text,
        score=score,
        metadata=metadata,
    )


class TestCosineSimilarity:
    """Test cosine similarity computation."""

    def test_identical_vectors(self):
        """Identical vectors should have similarity of 1.0."""
        vec = np.array([1.0, 2.0, 3.0])
        sim = cosine_similarity(vec, vec)
        assert sim == pytest.approx(1.0)

    def test_orthogonal_vectors(self):
        """Orthogonal vectors should have similarity of 0.0."""
        vec1 = np.array([1.0, 0.0])
        vec2 = np.array([0.0, 1.0])
        sim = cosine_similarity(vec1, vec2)
        assert sim == pytest.approx(0.0, abs=1e-6)

    def test_opposite_vectors(self):
        """Opposite vectors should have similarity of -1.0."""
        vec1 = np.array([1.0, 2.0, 3.0])
        vec2 = np.array([-1.0, -2.0, -3.0])
        sim = cosine_similarity(vec1, vec2)
        assert sim == pytest.approx(-1.0)

    def test_zero_vector(self):
        """Zero vector should have similarity of 0.0."""
        vec1 = np.array([1.0, 2.0, 3.0])
        vec2 = np.array([0.0, 0.0, 0.0])
        sim = cosine_similarity(vec1, vec2)
        assert sim == pytest.approx(0.0, abs=1e-6)


class TestDocumentDiversity:
    """Test document-level diversity filtering."""

    def test_cap_chunks_per_document(self):
        """Should cap chunks per document."""
        chunks = [
            create_chunk("1", 1.0, doc_id="doc1"),
            create_chunk("2", 0.9, doc_id="doc1"),
            create_chunk("3", 0.8, doc_id="doc1"),
            create_chunk("4", 0.7, doc_id="doc2"),
            create_chunk("5", 0.6, doc_id="doc2"),
        ]

        result = apply_document_diversity(chunks, max_per_doc=2)

        # Should have 4 chunks (2 from doc1, 2 from doc2)
        assert len(result) == 4
        assert result[0]["id"] == "1"
        assert result[1]["id"] == "2"
        assert result[2]["id"] == "4"
        assert result[3]["id"] == "5"

    def test_no_limit_when_max_per_doc_zero(self):
        """Should not limit when max_per_doc is 0."""
        chunks = [
            create_chunk("1", 1.0, doc_id="doc1"),
            create_chunk("2", 0.9, doc_id="doc1"),
            create_chunk("3", 0.8, doc_id="doc1"),
        ]

        result = apply_document_diversity(chunks, max_per_doc=0)

        assert len(result) == 3

    def test_single_document(self):
        """Should handle single document correctly."""
        chunks = [
            create_chunk("1", 1.0, doc_id="doc1"),
            create_chunk("2", 0.9, doc_id="doc1"),
            create_chunk("3", 0.8, doc_id="doc1"),
        ]

        result = apply_document_diversity(chunks, max_per_doc=2)

        assert len(result) == 2
        assert result[0]["id"] == "1"
        assert result[1]["id"] == "2"

    def test_empty_chunks(self):
        """Should handle empty chunk list."""
        result = apply_document_diversity([], max_per_doc=2)
        assert len(result) == 0


class TestTemporalDiversity:
    """Test temporal diversity filtering."""

    def test_mix_recent_and_historical(self):
        """Should mix recent and historical content."""
        now = datetime.now(timezone.utc)
        recent_time = now.isoformat()
        old_time = (now - timedelta(days=60)).isoformat()

        chunks = [
            create_chunk("1", 1.0, modified_at=recent_time),
            create_chunk("2", 0.9, modified_at=recent_time),
            create_chunk("3", 0.8, modified_at=recent_time),
            create_chunk("4", 0.7, modified_at=old_time),
            create_chunk("5", 0.6, modified_at=old_time),
        ]

        result = apply_temporal_diversity(chunks, recent_days=30, mix_ratio=0.6)

        # Should have 3 recent (60% of 5) and 2 historical (40% of 5)
        assert len(result) == 5
        # Check that we have both recent and historical
        recent_count = sum(1 for c in result if c["metadata"].get("modified_at") == recent_time)
        historical_count = sum(1 for c in result if c["metadata"].get("modified_at") == old_time)
        assert recent_count == 3
        assert historical_count == 2

    def test_no_timestamps(self):
        """Should handle chunks without timestamps."""
        chunks = [
            create_chunk("1", 1.0),
            create_chunk("2", 0.9),
        ]

        result = apply_temporal_diversity(chunks, recent_days=30, mix_ratio=0.5)

        # Should treat all as historical
        assert len(result) <= len(chunks)

    def test_empty_chunks(self):
        """Should handle empty chunk list."""
        result = apply_temporal_diversity([], recent_days=30, mix_ratio=0.5)
        assert len(result) == 0


class TestMMRRerank:
    """Test MMR reranking algorithm."""

    def test_lambda_one_pure_relevance(self):
        """Lambda=1.0 should return relevance-only ranking."""
        query_emb = np.array([1.0, 0.0, 0.0])

        chunks = [
            create_chunk("1", 1.0, embedding=[1.0, 0.0, 0.0]),  # Most relevant
            create_chunk("2", 0.8, embedding=[0.8, 0.2, 0.0]),
            create_chunk("3", 0.6, embedding=[0.6, 0.4, 0.0]),
        ]

        result = mmr_rerank(query_emb, chunks, lambda_param=1.0)

        # Should maintain relevance order
        assert len(result) == 3
        assert result[0]["id"] == "1"
        assert result[1]["id"] == "2"
        assert result[2]["id"] == "3"

    def test_lambda_zero_max_diversity(self):
        """Lambda=0.0 should maximize diversity."""
        query_emb = np.array([1.0, 0.0, 0.0])

        # Create chunks where two are very similar
        chunks = [
            create_chunk("1", 1.0, embedding=[1.0, 0.0, 0.0]),
            create_chunk("2", 0.9, embedding=[0.99, 0.01, 0.0]),  # Very similar to 1
            create_chunk("3", 0.6, embedding=[0.0, 1.0, 0.0]),  # Orthogonal to 1 and 2
        ]

        result = mmr_rerank(query_emb, chunks, lambda_param=0.0, top_k=2)

        # Should select 1 and 3 (most diverse)
        assert len(result) == 2
        assert result[0]["id"] == "1"  # First is always selected
        assert result[1]["id"] == "3"  # Second should be most diverse from first

    def test_lambda_balanced(self):
        """Lambda=0.5 should balance relevance and diversity."""
        query_emb = np.array([1.0, 0.0, 0.0])

        chunks = [
            create_chunk("1", 1.0, embedding=[1.0, 0.0, 0.0]),
            create_chunk("2", 0.9, embedding=[0.99, 0.01, 0.0]),
            create_chunk("3", 0.6, embedding=[0.0, 1.0, 0.0]),
        ]

        result = mmr_rerank(query_emb, chunks, lambda_param=0.5, top_k=2)

        # Should have some balance between relevance and diversity
        assert len(result) == 2
        assert result[0]["id"] == "1"  # First is always highest relevance

    def test_top_k_limit(self):
        """Should respect top_k limit."""
        query_emb = np.array([1.0, 0.0, 0.0])

        chunks = [
            create_chunk("1", 1.0, embedding=[1.0, 0.0, 0.0]),
            create_chunk("2", 0.9, embedding=[0.8, 0.2, 0.0]),
            create_chunk("3", 0.8, embedding=[0.6, 0.4, 0.0]),
            create_chunk("4", 0.7, embedding=[0.4, 0.6, 0.0]),
        ]

        result = mmr_rerank(query_emb, chunks, lambda_param=0.7, top_k=2)

        assert len(result) == 2

    def test_empty_chunks(self):
        """Should handle empty chunk list."""
        query_emb = np.array([1.0, 0.0, 0.0])
        result = mmr_rerank(query_emb, [], lambda_param=0.7)
        assert len(result) == 0

    def test_single_chunk(self):
        """Should handle single chunk."""
        query_emb = np.array([1.0, 0.0, 0.0])
        chunks = [create_chunk("1", 1.0, embedding=[1.0, 0.0, 0.0])]

        result = mmr_rerank(query_emb, chunks, lambda_param=0.7)

        assert len(result) == 1
        assert result[0]["id"] == "1"

    def test_no_embeddings_fallback(self):
        """Should fall back to score-based ordering when no embeddings."""
        query_emb = np.array([1.0, 0.0, 0.0])

        chunks = [
            create_chunk("1", 1.0),  # No embedding
            create_chunk("2", 0.9),
            create_chunk("3", 0.8),
        ]

        result = mmr_rerank(query_emb, chunks, lambda_param=0.7)

        # Should return original ordering based on scores
        assert len(result) == 3
        assert result[0]["id"] == "1"

    def test_lambda_clipping(self):
        """Should clip lambda to [0, 1] range."""
        query_emb = np.array([1.0, 0.0, 0.0])
        chunks = [
            create_chunk("1", 1.0, embedding=[1.0, 0.0, 0.0]),
            create_chunk("2", 0.9, embedding=[0.8, 0.2, 0.0]),
        ]

        # Should not raise error, should clip to 1.0
        result = mmr_rerank(query_emb, chunks, lambda_param=1.5)
        assert len(result) == 2

        # Should not raise error, should clip to 0.0
        result = mmr_rerank(query_emb, chunks, lambda_param=-0.5)
        assert len(result) == 2


class TestApplyDiversity:
    """Test the main apply_diversity function."""

    def test_document_mode(self):
        """Should apply document-level diversity."""
        chunks = [
            create_chunk("1", 1.0, doc_id="doc1"),
            create_chunk("2", 0.9, doc_id="doc1"),
            create_chunk("3", 0.8, doc_id="doc1"),
            create_chunk("4", 0.7, doc_id="doc2"),
        ]

        result = apply_diversity(
            chunks=chunks,
            mode="document",
            max_per_doc=2,
        )

        assert len(result) == 3  # 2 from doc1, 1 from doc2

    def test_semantic_mode(self):
        """Should apply semantic MMR."""
        query_emb = np.array([1.0, 0.0, 0.0])

        chunks = [
            create_chunk("1", 1.0, embedding=[1.0, 0.0, 0.0]),
            create_chunk("2", 0.9, embedding=[0.99, 0.01, 0.0]),
            create_chunk("3", 0.6, embedding=[0.0, 1.0, 0.0]),
        ]

        result = apply_diversity(
            chunks=chunks,
            query_embedding=query_emb,
            mode="semantic",
            lambda_param=0.5,
        )

        assert len(result) == 3

    def test_semantic_mode_without_embedding(self):
        """Should fall back to document mode if no query embedding."""
        chunks = [
            create_chunk("1", 1.0, doc_id="doc1"),
            create_chunk("2", 0.9, doc_id="doc1"),
            create_chunk("3", 0.8, doc_id="doc2"),
        ]

        result = apply_diversity(
            chunks=chunks,
            mode="semantic",
            max_per_doc=2,
        )

        # Should fall back to document mode
        assert len(result) == 3

    def test_hybrid_mode(self):
        """Should apply hybrid diversity (document + semantic)."""
        query_emb = np.array([1.0, 0.0, 0.0])

        chunks = [
            create_chunk("1", 1.0, doc_id="doc1", embedding=[1.0, 0.0, 0.0]),
            create_chunk("2", 0.9, doc_id="doc1", embedding=[0.99, 0.01, 0.0]),
            create_chunk("3", 0.8, doc_id="doc1", embedding=[0.98, 0.02, 0.0]),
            create_chunk("4", 0.7, doc_id="doc2", embedding=[0.0, 1.0, 0.0]),
        ]

        result = apply_diversity(
            chunks=chunks,
            query_embedding=query_emb,
            mode="hybrid",
            lambda_param=0.7,
            max_per_doc=2,
        )

        # Should first apply document diversity (2 per doc), then MMR
        assert len(result) <= 3

    def test_temporal_mode(self):
        """Should apply temporal diversity."""
        now = datetime.now(timezone.utc)
        recent_time = now.isoformat()
        old_time = (now - timedelta(days=60)).isoformat()

        chunks = [
            create_chunk("1", 1.0, modified_at=recent_time),
            create_chunk("2", 0.9, modified_at=recent_time),
            create_chunk("3", 0.8, modified_at=old_time),
        ]

        result = apply_diversity(
            chunks=chunks,
            mode="temporal",
            temporal_enabled=True,
            temporal_recent_days=30,
        )

        assert len(result) <= len(chunks)

    def test_unknown_mode(self):
        """Should return original chunks for unknown mode."""
        chunks = [
            create_chunk("1", 1.0),
            create_chunk("2", 0.9),
        ]

        result = apply_diversity(
            chunks=chunks,
            mode="unknown_mode",  # type: ignore
        )

        assert len(result) == len(chunks)

    def test_empty_chunks(self):
        """Should handle empty chunk list."""
        result = apply_diversity(chunks=[], mode="hybrid")
        assert len(result) == 0


class TestComputeDiversityMetrics:
    """Test diversity metrics computation."""

    def test_unique_docs_count(self):
        """Should count unique documents."""
        chunks = [
            create_chunk("1", 1.0, doc_id="doc1"),
            create_chunk("2", 0.9, doc_id="doc1"),
            create_chunk("3", 0.8, doc_id="doc2"),
        ]

        metrics = compute_diversity_metrics(chunks)

        assert metrics["unique_docs"] == 2
        assert metrics["doc_distribution"] == {"doc1": 2, "doc2": 1}

    def test_pairwise_similarity(self):
        """Should compute average pairwise similarity."""
        chunks = [
            create_chunk("1", 1.0, embedding=[1.0, 0.0, 0.0]),
            create_chunk("2", 0.9, embedding=[1.0, 0.0, 0.0]),  # Identical to 1
            create_chunk("3", 0.8, embedding=[0.0, 1.0, 0.0]),  # Orthogonal
        ]

        metrics = compute_diversity_metrics(chunks)

        assert metrics["avg_pairwise_similarity"] is not None
        assert 0.0 <= metrics["avg_pairwise_similarity"] <= 1.0

    def test_redundancy_rate(self):
        """Should compute redundancy rate."""
        chunks = [
            create_chunk("1", 1.0, embedding=[1.0, 0.0, 0.0]),
            create_chunk("2", 0.9, embedding=[0.99, 0.01, 0.0]),  # Very similar to 1
            create_chunk("3", 0.8, embedding=[0.0, 1.0, 0.0]),  # Different
        ]

        metrics = compute_diversity_metrics(chunks)

        assert metrics["redundancy_rate"] is not None
        assert 0.0 <= metrics["redundancy_rate"] <= 1.0

    def test_no_embeddings(self):
        """Should handle chunks without embeddings."""
        chunks = [
            create_chunk("1", 1.0),
            create_chunk("2", 0.9),
        ]

        metrics = compute_diversity_metrics(chunks)

        assert metrics["avg_pairwise_similarity"] is None
        assert metrics["redundancy_rate"] is None

    def test_empty_chunks(self):
        """Should handle empty chunk list."""
        metrics = compute_diversity_metrics([])

        assert metrics["unique_docs"] == 0
        assert metrics["doc_distribution"] == {}
        assert metrics["avg_pairwise_similarity"] is None
        assert metrics["redundancy_rate"] is None

    def test_single_chunk(self):
        """Should handle single chunk."""
        chunks = [create_chunk("1", 1.0, embedding=[1.0, 0.0, 0.0])]

        metrics = compute_diversity_metrics(chunks)

        assert metrics["unique_docs"] == 1
        assert metrics["avg_pairwise_similarity"] is None  # Need at least 2 for pairwise
        assert metrics["redundancy_rate"] is None
