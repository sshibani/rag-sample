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
