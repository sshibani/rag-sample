from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List

import pytest

from pipeline import ingest_pipeline


class DummyEmbedder:
    def __init__(self) -> None:
        self._dim = 3

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        return [[float(i), 0.0, 1.0] for i, _ in enumerate(texts)]

    def dim(self) -> int:
        return self._dim


class DummyStore:
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        self.upsert_calls: List[Dict[str, Any]] = []
        self.collection_created = False

    def ensure_collection(self, embeddings: DummyEmbedder) -> None:
        assert embeddings.dim() == 3
        self.collection_created = True

    def upsert(self, vectors: List[List[float]], payloads: List[Dict[str, Any]], ids: List[str], batch_size: int = 256) -> None:
        self.upsert_calls.append(
            {
                "vectors": vectors,
                "payloads": payloads,
                "ids": ids,
                "batch_size": batch_size,
            }
        )


@pytest.fixture(autouse=True)
def patch_ingest(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ingest_pipeline, "_instantiate_embeddings", lambda provider: DummyEmbedder())
    monkeypatch.setattr(ingest_pipeline, "QdrantVectorStore", lambda: DummyStore())


def test_ingest_pipeline_produces_chunks(tmp_path: Path) -> None:
    doc_path = tmp_path / "doc.md"
    doc_path.write_text("Hello world. " * 10, encoding="utf-8")

    summary = ingest_pipeline.run_ingest_pipeline([str(doc_path)])
    assert summary.added == 1
    assert summary.vector_dim == 3


def test_ingest_pipeline_multiple_files(tmp_path: Path) -> None:
    """Test ingesting multiple files."""
    doc1 = tmp_path / "doc1.md"
    doc2 = tmp_path / "doc2.md"
    doc1.write_text("First document. " * 10, encoding="utf-8")
    doc2.write_text("Second document. " * 10, encoding="utf-8")

    summary = ingest_pipeline.run_ingest_pipeline([str(doc1), str(doc2)])
    assert summary.added >= 2
    assert summary.vector_dim == 3


def test_ingest_pipeline_with_custom_chunk_size(tmp_path: Path) -> None:
    """Test ingesting with custom chunk size."""
    doc_path = tmp_path / "doc.md"
    doc_path.write_text("Hello world. " * 100, encoding="utf-8")

    summary = ingest_pipeline.run_ingest_pipeline([str(doc_path)], chunk_size=50, chunk_overlap=10)
    # Smaller chunk size should produce more chunks
    assert summary.added >= 1
    assert summary.vector_dim == 3


def test_ingest_pipeline_with_custom_batch_size(tmp_path: Path) -> None:
    """Test ingesting with custom batch size."""
    doc_path = tmp_path / "doc.md"
    doc_path.write_text("Content. " * 50, encoding="utf-8")

    summary = ingest_pipeline.run_ingest_pipeline([str(doc_path)], batch_size=128)
    assert summary.added >= 1


def test_ingest_pipeline_with_preloaded_documents() -> None:
    """Test ingesting pre-loaded documents."""
    from data.loaders import Document

    docs = [
        Document(
            id="doc:test:1",
            content="Test document content",
            metadata={"source": "test", "file_name": "test.txt"}
        )
    ]

    summary = ingest_pipeline.run_ingest_pipeline(paths=None, documents=docs)
    assert summary.added >= 1
    assert summary.vector_dim == 3


def test_ingest_pipeline_no_input_raises_error() -> None:
    """Test that no input raises IngestPipelineError."""
    from pipeline.errors import IngestPipelineError

    with pytest.raises(IngestPipelineError, match="No input documents provided"):
        ingest_pipeline.run_ingest_pipeline(paths=None, documents=None)


def test_ingest_pipeline_empty_documents_returns_zero() -> None:
    """Test that empty documents return zero chunks."""
    summary = ingest_pipeline.run_ingest_pipeline(paths=None, documents=[])
    assert summary.added == 0
    assert summary.vector_dim == 0


def test_ingest_pipeline_openai_provider(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test with OpenAI embedding provider."""
    doc_path = tmp_path / "doc.txt"
    doc_path.write_text("Test content", encoding="utf-8")

    # Reset the patch to test provider selection
    def mock_instantiate(provider: str):
        if provider == "openai":
            return DummyEmbedder()
        raise ValueError(f"Unsupported provider: {provider}")

    monkeypatch.setattr(ingest_pipeline, "_instantiate_embeddings", mock_instantiate)
    monkeypatch.setattr(ingest_pipeline, "QdrantVectorStore", lambda: DummyStore())

    summary = ingest_pipeline.run_ingest_pipeline([str(doc_path)], embedding_provider="openai")
    assert summary.added >= 1


def test_ingest_pipeline_hf_provider(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test with HuggingFace embedding provider."""
    doc_path = tmp_path / "doc.txt"
    doc_path.write_text("Test content", encoding="utf-8")

    def mock_instantiate(provider: str):
        if provider in {"hf", "huggingface"}:
            return DummyEmbedder()
        raise ValueError(f"Unsupported provider: {provider}")

    monkeypatch.setattr(ingest_pipeline, "_instantiate_embeddings", mock_instantiate)
    monkeypatch.setattr(ingest_pipeline, "QdrantVectorStore", lambda: DummyStore())

    summary = ingest_pipeline.run_ingest_pipeline([str(doc_path)], embedding_provider="hf")
    assert summary.added >= 1


def test_ingest_pipeline_invalid_provider_raises_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test that invalid provider raises ValueError."""
    doc_path = tmp_path / "doc.txt"
    doc_path.write_text("Test content", encoding="utf-8")

    def mock_instantiate(provider: str):
        if provider not in {"openai", "hf", "huggingface"}:
            raise ValueError(f"Unsupported embedding provider: {provider}")
        return DummyEmbedder()

    monkeypatch.setattr(ingest_pipeline, "_instantiate_embeddings", mock_instantiate)
    monkeypatch.setattr(ingest_pipeline, "QdrantVectorStore", lambda: DummyStore())

    with pytest.raises(ValueError, match="Unsupported embedding provider"):
        ingest_pipeline.run_ingest_pipeline([str(doc_path)], embedding_provider="invalid")


def test_ingest_pipeline_vector_store_connection_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test handling of vector store connection errors."""
    from vectorstore.errors import VectorStoreConnectionError
    from pipeline.errors import IngestPipelineError

    doc_path = tmp_path / "doc.txt"
    doc_path.write_text("Test content", encoding="utf-8")

    class FailingStore(DummyStore):
        def ensure_collection(self, embeddings):
            raise VectorStoreConnectionError("Cannot connect to vector store")

    monkeypatch.setattr(ingest_pipeline, "_instantiate_embeddings", lambda provider: DummyEmbedder())
    monkeypatch.setattr(ingest_pipeline, "QdrantVectorStore", lambda: FailingStore())

    with pytest.raises(IngestPipelineError, match="Failed to prepare vector collection"):
        ingest_pipeline.run_ingest_pipeline([str(doc_path)])


def test_ingest_pipeline_vector_store_upsert_error(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Test handling of vector store upsert errors."""
    from vectorstore.errors import VectorStoreError
    from pipeline.errors import IngestPipelineError

    doc_path = tmp_path / "doc.txt"
    doc_path.write_text("Test content", encoding="utf-8")

    class FailingUpsertStore(DummyStore):
        def upsert(self, vectors, payloads, ids, batch_size=256):
            raise VectorStoreError("Upsert failed")

    monkeypatch.setattr(ingest_pipeline, "_instantiate_embeddings", lambda provider: DummyEmbedder())
    monkeypatch.setattr(ingest_pipeline, "QdrantVectorStore", lambda: FailingUpsertStore())

    with pytest.raises(IngestPipelineError, match="Failed to upsert vectors"):
        ingest_pipeline.run_ingest_pipeline([str(doc_path)])


def test_build_payload_function() -> None:
    """Test _build_payload function."""
    from data.chunkers import Chunk

    chunk = Chunk(
        id="chunk:1",
        text="Test chunk text",
        metadata={"doc_id": "doc:1", "chunk_id": 0, "source": "test.txt"}
    )

    payload = ingest_pipeline._build_payload(chunk)

    assert "text" in payload
    assert payload["text"] == "Test chunk text"
    assert payload["doc_id"] == "doc:1"
    assert payload["chunk_id"] == 0
    assert payload["source"] == "test.txt"
    assert "ingest_time" in payload


def test_build_payload_preserves_existing_ingest_time() -> None:
    """Test that _build_payload preserves existing ingest_time."""
    from data.chunkers import Chunk

    existing_time = "2024-01-01T00:00:00+00:00"
    chunk = Chunk(
        id="chunk:1",
        text="Test chunk",
        metadata={"doc_id": "doc:1", "ingest_time": existing_time}
    )

    payload = ingest_pipeline._build_payload(chunk)
    assert payload["ingest_time"] == existing_time


def test_ingest_pipeline_per_doc_counts(tmp_path: Path) -> None:
    """Test that per_doc_counts is correctly populated."""
    doc1 = tmp_path / "doc1.txt"
    doc2 = tmp_path / "doc2.txt"
    doc1.write_text("Content for document one. " * 20, encoding="utf-8")
    doc2.write_text("Content for document two. " * 20, encoding="utf-8")

    summary = ingest_pipeline.run_ingest_pipeline([str(doc1), str(doc2)])

    # per_doc_counts should have entries for each document
    assert isinstance(summary.per_doc_counts, dict)
    assert len(summary.per_doc_counts) >= 2
