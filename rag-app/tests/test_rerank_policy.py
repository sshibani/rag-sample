"""Tests for reranking policy improvements."""

from __future__ import annotations

import pytest
from unittest.mock import Mock, patch

from pipeline.query_pipeline import _calculate_score_stddev, _count_query_tokens
from retrieval.retriever import RetrievedChunk


class TestScoreDispersion:
    """Test score standard deviation calculation."""

    def test_stddev_empty_list(self):
        """Test standard deviation with empty list."""
        chunks: list[RetrievedChunk] = []
        stddev = _calculate_score_stddev(chunks)
        assert stddev == 0.0

    def test_stddev_single_chunk(self):
        """Test standard deviation with single chunk."""
        chunks: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={}),
        ]
        stddev = _calculate_score_stddev(chunks)
        assert stddev == 0.0

    def test_stddev_identical_scores(self):
        """Test standard deviation with identical scores."""
        chunks: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.5, metadata={}),
            RetrievedChunk(id="2", text="text2", score=0.5, metadata={}),
            RetrievedChunk(id="3", text="text3", score=0.5, metadata={}),
        ]
        stddev = _calculate_score_stddev(chunks)
        assert stddev == 0.0

    def test_stddev_high_dispersion(self):
        """Test standard deviation with high score dispersion."""
        chunks: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={}),
            RetrievedChunk(id="2", text="text2", score=0.5, metadata={}),
            RetrievedChunk(id="3", text="text3", score=0.1, metadata={}),
        ]
        stddev = _calculate_score_stddev(chunks)
        # High dispersion should have significant stddev
        assert stddev > 0.2

    def test_stddev_low_dispersion(self):
        """Test standard deviation with low score dispersion."""
        chunks: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.85, metadata={}),
            RetrievedChunk(id="2", text="text2", score=0.84, metadata={}),
            RetrievedChunk(id="3", text="text3", score=0.83, metadata={}),
        ]
        stddev = _calculate_score_stddev(chunks)
        # Low dispersion should have small stddev
        assert stddev < 0.02

    def test_stddev_calculation_accuracy(self):
        """Test standard deviation calculation is accurate."""
        chunks: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=1.0, metadata={}),
            RetrievedChunk(id="2", text="text2", score=2.0, metadata={}),
            RetrievedChunk(id="3", text="text3", score=3.0, metadata={}),
        ]
        stddev = _calculate_score_stddev(chunks)
        # Mean = 2.0, variance = ((1-2)^2 + (2-2)^2 + (3-2)^2) / 3 = 2/3
        # stddev = sqrt(2/3) ≈ 0.816
        assert abs(stddev - 0.816) < 0.01


class TestQueryTokenCounting:
    """Test query token counting."""

    def test_count_empty_query(self):
        """Test counting tokens in empty query."""
        assert _count_query_tokens("") == 0

    def test_count_single_word(self):
        """Test counting tokens in single word query."""
        assert _count_query_tokens("hello") == 1

    def test_count_multiple_words(self):
        """Test counting tokens in multi-word query."""
        assert _count_query_tokens("what is machine learning") == 4

    def test_count_with_extra_spaces(self):
        """Test counting tokens with extra spaces."""
        assert _count_query_tokens("  hello   world  ") == 2

    def test_count_with_punctuation(self):
        """Test counting tokens with punctuation."""
        # Punctuation is not split, so "what's" counts as one token
        assert _count_query_tokens("what's your name?") == 3


class TestRerankPolicyIntegration:
    """Integration tests for rerank policy."""

    @pytest.fixture
    def mock_settings(self):
        """Create mock settings."""
        settings = Mock()
        settings.rerank_provider = "cohere"
        settings.rerank_min_query_tokens = 2
        settings.rerank_score_stddev_threshold = 0.05
        settings.rerank_ann_k = 32
        settings.rerank_top_k = 6
        settings.rerank_batch_size = 16
        settings.rerank_timeout_ms = 1500
        settings.rerank_max_chars_per_chunk = 2000
        settings.rerank_diversity_per_doc = 3
        settings.cohere_api_key = "test_key"
        return settings

    def test_skip_rerank_short_query(self, mock_settings):
        """Test that rerank is skipped for short queries."""
        from pipeline.query_pipeline import _run_rerank

        chunks: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={}),
            RetrievedChunk(id="2", text="text2", score=0.8, metadata={}),
        ]

        # Single word query (< 2 tokens)
        result_chunks, scores, metrics = _run_rerank(
            "test",
            chunks,
            settings=mock_settings,
            final_target=6,
            fallback_target=5,
        )

        assert metrics["skipped_reason"] == "short_query"
        assert metrics["rerank_enabled"] is False
        assert len(result_chunks) <= 5

    def test_skip_rerank_low_dispersion(self, mock_settings):
        """Test that rerank is skipped for low score dispersion."""
        from pipeline.query_pipeline import _run_rerank

        # Chunks with very similar scores (low dispersion)
        chunks: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.850, metadata={}),
            RetrievedChunk(id="2", text="text2", score=0.849, metadata={}),
            RetrievedChunk(id="3", text="text3", score=0.848, metadata={}),
        ]

        result_chunks, scores, metrics = _run_rerank(
            "what is machine learning",  # Long enough query
            chunks,
            settings=mock_settings,
            final_target=6,
            fallback_target=5,
        )

        assert metrics["skipped_reason"] == "low_score_dispersion"
        assert metrics["rerank_enabled"] is False
        assert "score_stddev" in metrics
        assert metrics["score_stddev"] < 0.05

    def test_rerank_proceeds_high_dispersion(self, mock_settings):
        """Test that rerank proceeds with high score dispersion."""
        from pipeline.query_pipeline import _run_rerank

        # Chunks with varied scores (high dispersion)
        chunks: list[RetrievedChunk] = [
            RetrievedChunk(id="1", text="text1", score=0.9, metadata={}),
            RetrievedChunk(id="2", text="text2", score=0.5, metadata={}),
            RetrievedChunk(id="3", text="text3", score=0.2, metadata={}),
        ]

        # Mock the reranker to avoid actual API calls
        with patch("pipeline.query_pipeline.build_reranker") as mock_build_reranker:
            mock_reranker = Mock()
            mock_reranker.score.return_value = [0.95, 0.85, 0.75]
            mock_build_reranker.return_value = mock_reranker

            with patch("pipeline.query_pipeline.score_with_timeout") as mock_score:
                mock_score.return_value = [0.95, 0.85, 0.75]

                result_chunks, scores, metrics = _run_rerank(
                    "what is machine learning",  # Long enough query
                    chunks,
                    settings=mock_settings,
                    final_target=6,
                    fallback_target=5,
                )

                # Should proceed with reranking (not skip due to dispersion)
                # It might still be skipped for other reasons (e.g., provider not implemented)
                # but NOT for low_score_dispersion
                assert metrics["skipped_reason"] != "low_score_dispersion"


class TestRerankPolicyConfiguration:
    """Test rerank policy configuration."""

    def test_default_score_threshold(self):
        """Test default score threshold value."""
        from config.settings import get_settings

        settings = get_settings()
        assert hasattr(settings, "rerank_score_stddev_threshold")
        assert settings.rerank_score_stddev_threshold >= 0.0

    def test_min_query_tokens_config(self):
        """Test min query tokens configuration."""
        from config.settings import get_settings

        settings = get_settings()
        assert hasattr(settings, "rerank_min_query_tokens")
        assert settings.rerank_min_query_tokens >= 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
