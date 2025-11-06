from __future__ import annotations

from fastapi.testclient import TestClient

from api import server
from pipeline import ingest_pipeline, query_pipeline
from pipeline.errors import IngestPipelineError, QueryPipelineError


def _ingest_summary(added: int = 5) -> ingest_pipeline.IngestSummary:
    return ingest_pipeline.IngestSummary(
        added=added,
        vector_dim=3,
        collection="docs",
        duration_ms=42,
    )


def test_query_endpoint_returns_answer(monkeypatch):
    def _fake_run_query(question: str, **_: object) -> dict[str, object]:
        return {
            "answer": "Test answer [doc:0]",
            "citations": [{"id": "doc:0", "source": "doc.md"}],
            "snippets": [
                {"id": "chunk-1", "text": "Snippet", "score": 0.9, "metadata": {"doc_id": "doc", "chunk_index": "0"}}
            ],
        }

    monkeypatch.setattr(server, "run_query_pipeline", _fake_run_query)
    client = TestClient(server.app)

    response = client.post("/query", json={"question": "What is RAG?"})
    assert response.status_code == 200
    data = response.json()
    assert data["answer"].startswith("Test answer")
    assert data["citations"][0]["id"] == "doc:0"


def test_query_endpoint_handles_pipeline_error(monkeypatch):
    def _raise_query(*_: object, **__: object) -> dict[str, object]:
        raise QueryPipelineError("Vector search unavailable")

    monkeypatch.setattr(server, "run_query_pipeline", _raise_query)
    client = TestClient(server.app)

    response = client.post("/query", json={"question": "Will this fail?"})
    assert response.status_code == 500
    assert response.json()["detail"] == "Vector search unavailable"


def test_ingest_endpoint_runs_pipeline(monkeypatch):
    monkeypatch.setattr(server, "run_ingest_pipeline", lambda *args, **kwargs: _ingest_summary(added=7))
    client = TestClient(server.app)

    response = client.post(
        "/ingest",
        files=[("files", ("doc.md", "Hello world".encode("utf-8"), "text/markdown"))],
    )
    assert response.status_code == 200
    data = response.json()
    assert data["added"] == 7
    assert data["vectorDim"] == 3


def test_ingest_paths_endpoint(monkeypatch):
    monkeypatch.setattr(server, "run_ingest_pipeline", lambda *args, **kwargs: _ingest_summary(added=4))
    client = TestClient(server.app)

    response = client.post("/ingest/paths", json={"paths": ["docs/*.md"]})
    assert response.status_code == 200
    data = response.json()
    assert data["added"] == 4


def test_ingest_endpoint_handles_error(monkeypatch):
    def _raise_ingest(*_: object, **__: object) -> int:
        raise IngestPipelineError("Failed to reach Qdrant")

    monkeypatch.setattr(server, "run_ingest_pipeline", _raise_ingest)
    client = TestClient(server.app)

    response = client.post("/ingest/paths", json={"paths": ["docs/*.md"]})
    assert response.status_code == 500
    assert response.json()["detail"] == "Failed to reach Qdrant"


def test_health_endpoint(monkeypatch):
    class DummyStore:
        def __init__(self):
            class resp:
                collections = []

            self._collections = resp()

        def health_check(self):
            return self._collections

    monkeypatch.setattr(server, "QdrantVectorStore", DummyStore)
    client = TestClient(server.app)

    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
