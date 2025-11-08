"""Tests for retriever module."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from retrieval.retriever import Retriever


class TestRetriever:
    """Tests for Retriever class."""

    @pytest.fixture
    def mock_vectorstore(self) -> MagicMock:
        """Mock vector store."""
        store = MagicMock()
        store.search.return_value = [
            MagicMock(id="id1", score=0.95, payload={"text": "result 1", "doc_id": "doc:1"}),
            MagicMock(id="id2", score=0.87, payload={"text": "result 2", "doc_id": "doc:2"}),
            MagicMock(id="id3", score=0.82, payload={"text": "result 3", "doc_id": "doc:3"}),
        ]
        return store

    @pytest.fixture
    def mock_embedder(self) -> MagicMock:
        """Mock embedder."""
        embedder = MagicMock()
        embedder.embed_texts.return_value = [[0.1] * 384]
        return embedder

    def test_retriever_initialization(self, mock_vectorstore: MagicMock, mock_embedder: MagicMock) -> None:
        """Test retriever initialization."""
        retriever = Retriever(embeddings=mock_embedder, vector_store=mock_vectorstore)
        assert retriever.vector_store == mock_vectorstore
        assert retriever.embeddings == mock_embedder

    def test_retrieve_basic(self, mock_vectorstore: MagicMock, mock_embedder: MagicMock) -> None:
        """Test basic retrieval."""
        retriever = Retriever(embeddings=mock_embedder, vector_store=mock_vectorstore)

        results = retriever.retrieve("test query", limit=5)

        assert len(results) == 3
        assert results[0]["id"] == "id1"
        assert results[0]["score"] == 0.95
        assert results[0]["text"] == "result 1"
        assert "metadata" in results[0]

        # Verify embedder was called
        mock_embedder.embed_texts.assert_called_once_with(["test query"])

        # Verify search was called
        mock_vectorstore.search.assert_called_once()
        call_args = mock_vectorstore.search.call_args
        assert call_args[1]["top_k"] == 5

    def test_retrieve_with_custom_limit(self, mock_vectorstore: MagicMock, mock_embedder: MagicMock) -> None:
        """Test retrieval with custom limit."""
        retriever = Retriever(embeddings=mock_embedder, vector_store=mock_vectorstore)

        retriever.retrieve("test query", limit=10)

        call_args = mock_vectorstore.search.call_args
        assert call_args[1]["top_k"] == 10

    def test_retrieve_with_filters(self, mock_vectorstore: MagicMock, mock_embedder: MagicMock) -> None:
        """Test retrieval with Qdrant filters."""
        retriever = Retriever(embeddings=mock_embedder, vector_store=mock_vectorstore)

        filters = {"must": [{"key": "doc_id", "match": {"value": "doc:1"}}]}
        retriever.retrieve("test query", limit=5, filters=filters)

        call_args = mock_vectorstore.search.call_args
        assert call_args[1]["filters"] == filters

    def test_retrieve_empty_results(self, mock_vectorstore: MagicMock, mock_embedder: MagicMock) -> None:
        """Test retrieval with no results."""
        mock_vectorstore.search.return_value = []

        retriever = Retriever(embeddings=mock_embedder, vector_store=mock_vectorstore)
        results = retriever.retrieve("test query")

        assert len(results) == 0

    def test_retrieve_result_format(self, mock_vectorstore: MagicMock, mock_embedder: MagicMock) -> None:
        """Test that retrieve returns properly formatted results."""
        retriever = Retriever(embeddings=mock_embedder, vector_store=mock_vectorstore)

        results = retriever.retrieve("test query", limit=3)

        # Check result format
        for result in results:
            assert "id" in result
            assert "text" in result
            assert "score" in result
            assert "metadata" in result
            assert isinstance(result["metadata"], dict)
