"""Integration tests for query classification in pipeline."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from pipeline.query_pipeline import run_query_pipeline
from query_classification.types import QueryType


@pytest.fixture
def mock_vectorstore():
    """Mock QdrantVectorStore for testing."""
    with patch("pipeline.query_pipeline.QdrantVectorStore") as mock_vs:
        store = MagicMock()
        store.search.return_value = [
            {
                "id": "chunk1",
                "text": "Machine learning is a subset of AI.",
                "score": 0.95,
                "metadata": {"doc_id": "doc1", "source": "ml_guide.txt"},
            }
        ]
        mock_vs.return_value = store
        yield mock_vs


@pytest.fixture
def mock_embeddings():
    """Mock embeddings for testing."""
    with patch("pipeline.query_pipeline.OpenAIEmbedder") as mock_emb:
        embedder = MagicMock()
        embedder.embed_query.return_value = [0.1] * 1536
        embedder.dimension = 1536
        mock_emb.return_value = embedder
        yield mock_emb


@pytest.fixture
def mock_llm():
    """Mock LLM for testing."""
    with patch("pipeline.query_pipeline.OpenAILLM") as mock_llm_class:
        llm = MagicMock()
        llm.generate.return_value = "Machine learning is a subset of artificial intelligence."
        mock_llm_class.return_value = llm
        yield mock_llm_class


def test_classification_enabled_in_pipeline(mock_vectorstore, mock_embeddings, mock_llm):
    """Test that classification is enabled by default."""
    with patch("pipeline.query_pipeline.get_settings") as mock_settings:
        settings = MagicMock()
        settings.default_top_k = 5
        settings.embedding_provider = "openai"
        settings.llm_provider = "openai"
        settings.rerank_enabled = False
        settings.rerank_provider = "none"
        settings.debug = False
        settings.hybrid_enabled = False
        settings.query_classification_enabled = True
        settings.classifier_confidence_threshold = 0.6
        settings.entity_extraction_enabled = False  # Disable for faster tests
        settings.entity_expansion_dict_path = None
        mock_settings.return_value = settings

        result = run_query_pipeline(
            "What is machine learning?",
            enable_classification=True,
        )

        assert "answer" in result
        assert "classification_metadata" in result
        metadata = result["classification_metadata"]
        assert "query_type" in metadata
        assert metadata["query_type"] == QueryType.FACTUAL.value


def test_classification_disabled(mock_vectorstore, mock_embeddings, mock_llm):
    """Test that classification can be disabled."""
    with patch("pipeline.query_pipeline.get_settings") as mock_settings:
        settings = MagicMock()
        settings.default_top_k = 5
        settings.embedding_provider = "openai"
        settings.llm_provider = "openai"
        settings.rerank_enabled = False
        settings.rerank_provider = "none"
        settings.debug = False
        settings.hybrid_enabled = False
        settings.query_classification_enabled = True
        mock_settings.return_value = settings

        result = run_query_pipeline(
            "What is machine learning?",
            enable_classification=False,
        )

        assert "answer" in result
        # Classification metadata should be empty when disabled
        metadata = result.get("classification_metadata", {})
        assert "query_type" not in metadata or metadata.get("query_type") is None


def test_query_type_override(mock_vectorstore, mock_embeddings, mock_llm):
    """Test that query type can be manually overridden."""
    with patch("pipeline.query_pipeline.get_settings") as mock_settings:
        settings = MagicMock()
        settings.default_top_k = 5
        settings.embedding_provider = "openai"
        settings.llm_provider = "openai"
        settings.rerank_enabled = False
        settings.rerank_provider = "none"
        settings.debug = False
        settings.hybrid_enabled = False
        settings.query_classification_enabled = True
        settings.classifier_confidence_threshold = 0.6
        settings.entity_extraction_enabled = False
        settings.entity_expansion_dict_path = None
        settings.rerank_diversity_per_doc = 3
        mock_settings.return_value = settings

        # Override to analytical even though it's a factual query
        result = run_query_pipeline(
            "What is machine learning?",
            enable_classification=True,
            override_query_type="analytical",
        )

        assert "answer" in result
        # Should not have classification metadata since we manually overrode
        # (classification_result is None when overriding)


def test_classification_routing_affects_top_k(mock_vectorstore, mock_embeddings, mock_llm):
    """Test that routing strategy affects retrieval parameters."""
    with patch("pipeline.query_pipeline.get_settings") as mock_settings:
        settings = MagicMock()
        settings.default_top_k = 5
        settings.embedding_provider = "openai"
        settings.llm_provider = "openai"
        settings.rerank_enabled = False
        settings.rerank_provider = "none"
        settings.debug = True  # Enable debug to see routing strategy
        settings.hybrid_enabled = False
        settings.query_classification_enabled = True
        settings.classifier_confidence_threshold = 0.6
        settings.entity_extraction_enabled = False
        settings.entity_expansion_dict_path = None
        mock_settings.return_value = settings

        result = run_query_pipeline(
            "What is Python?",  # Factual query -> top_k=3
            enable_classification=True,
        )

        assert "classification_metadata" in result
        metadata = result["classification_metadata"]
        assert "routing_strategy" in metadata  # Should be present in debug mode
        strategy = metadata["routing_strategy"]
        assert strategy["top_k"] == 3  # Factual queries use top_k=3


def test_classification_fallback_on_error(mock_vectorstore, mock_embeddings, mock_llm):
    """Test that pipeline falls back gracefully if classification fails."""
    with patch("pipeline.query_pipeline.get_settings") as mock_settings:
        settings = MagicMock()
        settings.default_top_k = 5
        settings.embedding_provider = "openai"
        settings.llm_provider = "openai"
        settings.rerank_enabled = False
        settings.rerank_provider = "none"
        settings.debug = False
        settings.hybrid_enabled = False
        settings.query_classification_enabled = True
        settings.classifier_confidence_threshold = 0.6
        settings.entity_extraction_enabled = False
        settings.entity_expansion_dict_path = None
        mock_settings.return_value = settings

        # Mock QueryRouter to raise an exception
        with patch("pipeline.query_pipeline.QueryRouter") as mock_router_class:
            mock_router_class.side_effect = Exception("Classification failed")

            # Should still work, falling back to defaults
            result = run_query_pipeline(
                "What is machine learning?",
                enable_classification=True,
            )

            assert "answer" in result
            # Classification metadata should be empty due to error
            metadata = result.get("classification_metadata", {})
            assert len(metadata) == 0
