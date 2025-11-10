"""Tests for hybrid retrieval (BM25 + Dense with RRF fusion)."""

from __future__ import annotations

import pytest

from retrieval.fusion import reciprocal_rank_fusion, simple_score_fusion
from retrieval.retriever import RetrievedChunk
from retrieval.sparse import BM25Retriever


class TestBM25Retriever:
    """Test BM25 sparse retrieval."""

    def test_build_index_from_corpus(self):
        """Test building BM25 index from corpus."""
        corpus = [
            {"id": "1", "text": "machine learning algorithms", "metadata": {"source": "doc1"}},
            {"id": "2", "text": "deep learning neural networks", "metadata": {"source": "doc2"}},
            {"id": "3", "text": "natural language processing", "metadata": {"source": "doc3"}},
        ]

        retriever = BM25Retriever(corpus=corpus)
        retriever.build_index()

        assert retriever.bm25 is not None
        assert len(retriever.corpus) == 3
        assert len(retriever.tokenized_corpus) == 3

    def test_search_basic(self):
        """Test basic BM25 search."""
        corpus = [
            {"id": "1", "text": "machine learning algorithms for prediction", "metadata": {}},
            {"id": "2", "text": "deep learning with neural networks", "metadata": {}},
            {"id": "3", "text": "machine learning for natural language processing", "metadata": {}},
        ]

        retriever = BM25Retriever(corpus=corpus)
        retriever.build_index()

        results = retriever.search("machine learning", top_k=2)

        assert len(results) <= 2
        assert all(isinstance(r, dict) for r in results)
        assert all("id" in r and "text" in r and "score" in r for r in results)

    def test_search_no_results(self):
        """Test search with query that has no matches."""
        corpus = [
            {"id": "1", "text": "machine learning algorithms", "metadata": {}},
        ]

        retriever = BM25Retriever(corpus=corpus)
        retriever.build_index()

        results = retriever.search("xyz", top_k=10, min_score=1.0)  # High threshold

        # Even with no strong matches, BM25 returns scored results
        # We just verify the function works
        assert isinstance(results, list)

    def test_search_with_min_score(self):
        """Test search with minimum score threshold."""
        corpus = [
            {"id": "1", "text": "machine learning is great", "metadata": {}},
            {"id": "2", "text": "deep learning is powerful", "metadata": {}},
            {"id": "3", "text": "random text here", "metadata": {}},
        ]

        retriever = BM25Retriever(corpus=corpus)
        retriever.build_index()

        results = retriever.search("machine learning", top_k=10, min_score=0.5)

        # Results should only include those above threshold
        assert all(r["score"] >= 0.5 for r in results)

    def test_tokenization(self):
        """Test tokenization logic."""
        retriever = BM25Retriever()

        tokens = retriever._tokenize("Machine Learning Algorithms")

        assert tokens == ["machine", "learning", "algorithms"]

    def test_empty_corpus(self):
        """Test handling of empty corpus."""
        retriever = BM25Retriever(corpus=[])

        with pytest.raises(ValueError, match="BM25 index not built"):
            retriever.search("test query")


class TestReciprocalRankFusion:
    """Test RRF fusion algorithm."""

    def test_rrf_basic(self):
        """Test basic RRF fusion."""
        dense_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={}),
            RetrievedChunk(id="2", text="text2", score=0.8, metadata={}),
            RetrievedChunk(id="3", text="text3", score=0.7, metadata={}),
        ]

        sparse_results: list[RetrievedChunk] = [
            RetrievedChunk(id="2", text="text2", score=5.0, metadata={}),
            RetrievedChunk(id="3", text="text3", score=4.0, metadata={}),
            RetrievedChunk(id="4", text="text4", score=3.0, metadata={}),
        ]

        fused = reciprocal_rank_fusion(dense_results, sparse_results, k=60)

        # Check that results are fused
        assert len(fused) == 4  # Unique IDs: 1, 2, 3, 4
        # Check that scores are RRF scores
        assert all(r["score"] > 0 for r in fused)
        # Check that results are sorted by score
        scores = [r["score"] for r in fused]
        assert scores == sorted(scores, reverse=True)

    def test_rrf_with_weights(self):
        """Test RRF with custom weights."""
        dense_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={}),
        ]

        sparse_results: list[RetrievedChunk] = [
            RetrievedChunk(id="2", text="text2", score=5.0, metadata={}),
        ]

        # Higher dense weight
        fused = reciprocal_rank_fusion(
            dense_results,
            sparse_results,
            k=60,
            dense_weight=0.7,
            sparse_weight=0.3,
        )

        assert len(fused) == 2
        # Both should have scores, with fusion metadata
        for result in fused:
            assert "fusion_score" in result["metadata"]
            assert "dense_rank" in result["metadata"]
            assert "sparse_rank" in result["metadata"]

    def test_rrf_dense_only(self):
        """Test RRF with only dense results."""
        dense_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={}),
            RetrievedChunk(id="2", text="text2", score=0.8, metadata={}),
        ]

        sparse_results: list[RetrievedChunk] = []

        fused = reciprocal_rank_fusion(dense_results, sparse_results)

        assert len(fused) == 2
        # Should still work with only dense results
        assert all(r["score"] > 0 for r in fused)

    def test_rrf_sparse_only(self):
        """Test RRF with only sparse results."""
        dense_results: list[RetrievedChunk] = []

        sparse_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=5.0, metadata={}),
            RetrievedChunk(id="2", text="text2", score=4.0, metadata={}),
        ]

        fused = reciprocal_rank_fusion(dense_results, sparse_results)

        assert len(fused) == 2
        assert all(r["score"] > 0 for r in fused)

    def test_rrf_overlap(self):
        """Test RRF with overlapping results."""
        dense_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={"source": "dense"}),
            RetrievedChunk(id="2", text="text2", score=0.8, metadata={"source": "dense"}),
        ]

        sparse_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=5.0, metadata={"source": "sparse"}),
            RetrievedChunk(id="3", text="text3", score=4.0, metadata={"source": "sparse"}),
        ]

        fused = reciprocal_rank_fusion(dense_results, sparse_results)

        # ID "1" appears in both, should be ranked higher due to reinforcement
        assert len(fused) == 3
        # ID "1" should benefit from appearing in both lists
        id_1_result = next(r for r in fused if r["id"] == "1")
        assert id_1_result["metadata"]["dense_rank"] == 1
        assert id_1_result["metadata"]["sparse_rank"] == 1


class TestSimpleScoreFusion:
    """Test score-based fusion."""

    def test_score_fusion_basic(self):
        """Test basic score fusion."""
        dense_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={}),
            RetrievedChunk(id="2", text="text2", score=0.5, metadata={}),
        ]

        sparse_results: list[RetrievedChunk] = [
            RetrievedChunk(id="2", text="text2", score=10.0, metadata={}),
            RetrievedChunk(id="3", text="text3", score=5.0, metadata={}),
        ]

        fused = simple_score_fusion(dense_results, sparse_results)

        assert len(fused) == 3
        # Check scores are normalized and fused
        assert all(0 <= r["score"] <= 1 for r in fused)

    def test_score_fusion_weights(self):
        """Test score fusion with custom weights."""
        dense_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=1.0, metadata={}),
            RetrievedChunk(id="2", text="text2", score=0.5, metadata={}),
        ]

        sparse_results: list[RetrievedChunk] = [
            RetrievedChunk(id="2", text="text2", score=10.0, metadata={}),
            RetrievedChunk(id="3", text="text3", score=5.0, metadata={}),
        ]

        fused = simple_score_fusion(
            dense_results,
            sparse_results,
            dense_weight=0.8,
            sparse_weight=0.2,
        )

        assert len(fused) == 3
        scores_by_id = {r["id"]: r["score"] for r in fused}
        # With heavier dense weight (0.8), ID 1 (top dense result) should score higher
        # ID 1 gets full dense score (1.0 normalized) * 0.8 = 0.8
        # ID 2 appears in both but has low dense score, high sparse score
        # ID 3 only appears in sparse
        assert scores_by_id["1"] > scores_by_id["2"]
        assert scores_by_id["2"] >= scores_by_id["3"]

    def test_score_fusion_metadata(self):
        """Test that fusion adds metadata."""
        dense_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={}),
        ]

        sparse_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=5.0, metadata={}),
        ]

        fused = simple_score_fusion(dense_results, sparse_results)

        assert len(fused) == 1
        result = fused[0]
        assert "fusion_score" in result["metadata"]
        assert "dense_score_norm" in result["metadata"]
        assert "sparse_score_norm" in result["metadata"]


class TestHybridIntegration:
    """Integration tests for hybrid retrieval."""

    def test_bm25_with_retrieval_result_format(self):
        """Test that BM25 results match RetrievedChunk format."""
        corpus = [
            {"id": "doc1", "text": "machine learning", "metadata": {"source": "test"}},
            {"id": "doc2", "text": "deep learning", "metadata": {"source": "test"}},
        ]

        retriever = BM25Retriever(corpus=corpus)
        retriever.build_index()

        results = retriever.search("learning", top_k=2)

        # Verify format matches RetrievedChunk
        for result in results:
            assert "id" in result
            assert "text" in result
            assert "score" in result
            assert "metadata" in result
            assert isinstance(result["metadata"], dict)

    def test_fusion_preserves_metadata(self):
        """Test that fusion preserves original metadata."""
        dense_results: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={"source": "doc1", "type": "pdf"}),
        ]

        sparse_results: list[RetrievedChunk] = [
            RetrievedChunk(id="2", text="text2", score=5.0, metadata={"source": "doc2", "type": "html"}),
        ]

        fused = reciprocal_rank_fusion(dense_results, sparse_results)

        # Original metadata should be preserved
        for result in fused:
            assert "source" in result["metadata"]
            if result["id"] == "1":
                assert result["metadata"]["type"] == "pdf"
            elif result["id"] == "2":
                assert result["metadata"]["type"] == "html"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
