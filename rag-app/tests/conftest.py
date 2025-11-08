"""
Shared pytest fixtures for all tests.
"""
from __future__ import annotations

from typing import TYPE_CHECKING
from unittest.mock import MagicMock

import pytest

if TYPE_CHECKING:
    from embeddings.base import Embeddings
    from llm.base import LLM

# Import at runtime for fixtures
try:
    from qdrant_client import QdrantClient
except ImportError:
    QdrantClient = None  # type: ignore


@pytest.fixture
def mock_embedder() -> MagicMock:
    """Mock embeddings provider that returns deterministic vectors."""
    embedder = MagicMock(spec=["embed_texts", "embed_query", "dim"])
    embedder.dim.return_value = 384

    def mock_embed_texts(texts: list[str]) -> list[list[float]]:
        # Return deterministic vectors based on text length
        return [[float(i % 384) / 384.0 for i in range(384)] for _ in texts]

    def mock_embed_query(text: str) -> list[float]:
        return [float(i % 384) / 384.0 for i in range(384)]

    embedder.embed_texts.side_effect = mock_embed_texts
    embedder.embed_query.side_effect = mock_embed_query

    return embedder


@pytest.fixture
def mock_llm() -> MagicMock:
    """Mock LLM provider that returns deterministic responses."""
    llm = MagicMock(spec=["generate"])

    def mock_generate(messages: list[dict], **kwargs) -> dict:
        # Extract the question from messages
        user_message = next((m for m in messages if m.get("role") == "user"), None)
        content = user_message.get("content", "") if user_message else ""

        # Return a simple response based on the content
        return {
            "answer": f"This is a test answer based on the provided context. [doc:test:0]",
            "usage": {
                "prompt_tokens": len(content.split()),
                "completion_tokens": 15,
                "total_tokens": len(content.split()) + 15
            }
        }

    llm.generate.side_effect = mock_generate

    return llm


@pytest.fixture
def mock_vectorstore() -> MagicMock:
    """Mock QdrantClient for vector store operations."""
    client = MagicMock(spec=QdrantClient)

    # Mock collection operations
    client.collection_exists.return_value = False
    client.create_collection.return_value = True
    client.get_collection.return_value = MagicMock(
        points_count=0,
        vectors_config={"size": 384, "distance": "Cosine"}
    )
    client.get_collections.return_value = MagicMock(collections=[])

    # Mock point operations
    client.upsert.return_value = MagicMock(status="completed", operation_id=1)
    client.retrieve.return_value = []
    client.search.return_value = []
    client.scroll.return_value = ([], None)
    client.count.return_value = MagicMock(count=0)

    # Mock delete operations
    client.delete.return_value = True
    client.delete_collection.return_value = True

    return client


@pytest.fixture
def sample_documents() -> list[dict]:
    """Sample documents for testing."""
    return [
        {
            "id": "doc:test:1",
            "content": "This is a test document about machine learning. It contains information about neural networks and deep learning.",
            "metadata": {
                "source": "test_doc1.txt",
                "file_name": "test_doc1.txt",
                "file_path": "/tmp/test_doc1.txt"
            }
        },
        {
            "id": "doc:test:2",
            "content": "This is another test document about natural language processing. It discusses transformers and attention mechanisms.",
            "metadata": {
                "source": "test_doc2.txt",
                "file_name": "test_doc2.txt",
                "file_path": "/tmp/test_doc2.txt"
            }
        },
        {
            "id": "doc:test:3",
            "content": "A third document covering retrieval-augmented generation. RAG combines retrieval and generation for better answers.",
            "metadata": {
                "source": "test_doc3.txt",
                "file_name": "test_doc3.txt",
                "file_path": "/tmp/test_doc3.txt"
            }
        }
    ]


@pytest.fixture
def sample_chunks() -> list[dict]:
    """Sample chunks for testing."""
    return [
        {
            "id": "chunk:test:1:0",
            "text": "This is a test chunk from the first document about machine learning.",
            "doc_id": "doc:test:1",
            "chunk_id": 0,
            "metadata": {
                "source": "test_doc1.txt",
                "doc_id": "doc:test:1",
                "chunk_id": 0
            }
        },
        {
            "id": "chunk:test:1:1",
            "text": "Neural networks are the foundation of deep learning systems.",
            "doc_id": "doc:test:1",
            "chunk_id": 1,
            "metadata": {
                "source": "test_doc1.txt",
                "doc_id": "doc:test:1",
                "chunk_id": 1
            }
        },
        {
            "id": "chunk:test:2:0",
            "text": "Natural language processing uses transformers for understanding text.",
            "doc_id": "doc:test:2",
            "chunk_id": 0,
            "metadata": {
                "source": "test_doc2.txt",
                "doc_id": "doc:test:2",
                "chunk_id": 0
            }
        }
    ]


@pytest.fixture
def sample_retrieved_chunks() -> list[dict]:
    """Sample retrieved chunks with scores for testing."""
    return [
        {
            "id": "chunk:test:1:0",
            "text": "This is a test chunk from the first document about machine learning.",
            "score": 0.95,
            "metadata": {
                "source": "test_doc1.txt",
                "doc_id": "doc:test:1",
                "chunk_id": 0
            }
        },
        {
            "id": "chunk:test:2:0",
            "text": "Natural language processing uses transformers for understanding text.",
            "score": 0.87,
            "metadata": {
                "source": "test_doc2.txt",
                "doc_id": "doc:test:2",
                "chunk_id": 0
            }
        },
        {
            "id": "chunk:test:3:0",
            "text": "Retrieval-augmented generation combines retrieval and generation.",
            "score": 0.82,
            "metadata": {
                "source": "test_doc3.txt",
                "doc_id": "doc:test:3",
                "chunk_id": 0
            }
        }
    ]
