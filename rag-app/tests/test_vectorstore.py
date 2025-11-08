from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import httpx
import pytest

from config.settings import Settings
from vectorstore.errors import VectorStoreConnectionError
from vectorstore.qdrant_store import QdrantVectorStore


class DummyClient:
    def __init__(self, **kwargs: Any) -> None:
        self.init_kwargs = kwargs

    def get_collections(self) -> SimpleNamespace:
        return SimpleNamespace(collections=[])

    def recreate_collection(self, *args: Any, **kwargs: Any) -> None:  # pragma: no cover - not used
        pass

    def upsert(self, *args: Any, **kwargs: Any) -> None:  # pragma: no cover - not used
        pass

    def search(self, *args: Any, **kwargs: Any) -> list[Any]:  # pragma: no cover - not used
        return []


def test_vectorstore_rest_mode_initialization(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_client(**kwargs: Any) -> DummyClient:
        captured.update(kwargs)
        return DummyClient(**kwargs)

    settings = Settings(
        qdrant_mode="rest",
        qdrant_host="vector.local",
        qdrant_http_port=7000,
        qdrant_tls=False,
        qdrant_collection="demo",
    )

    monkeypatch.setattr("vectorstore.qdrant_store.QdrantClient", fake_client)
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    store = QdrantVectorStore()

    assert captured["url"] == "http://vector.local:7000"
    assert captured["prefer_grpc"] is False
    assert captured["https"] is False
    assert "api_key" not in captured
    assert store.use_grpc is False


def test_vectorstore_grpc_mode_initialization(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    def fake_client(**kwargs: Any) -> DummyClient:
        captured.update(kwargs)
        return DummyClient(**kwargs)

    settings = Settings(
        qdrant_mode="grpc",
        qdrant_host="vector.local",
        qdrant_grpc_port=7443,
        qdrant_tls=True,
        qdrant_api_key="secret",
        qdrant_collection="demo",
    )

    monkeypatch.setattr("vectorstore.qdrant_store.QdrantClient", fake_client)
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    store = QdrantVectorStore()

    assert captured["host"] == "vector.local"
    assert captured["grpc_port"] == 7443
    assert captured["prefer_grpc"] is True
    assert captured["https"] is True
    assert captured["api_key"] == "secret"
    assert store.use_grpc is True


def test_vectorstore_health_check_connection_error(monkeypatch: pytest.MonkeyPatch) -> None:
    class FailingClient(DummyClient):
        def get_collections(self) -> SimpleNamespace:
            raise httpx.HTTPError("boom")

    settings = Settings()

    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    store = QdrantVectorStore(client=FailingClient())

    with pytest.raises(VectorStoreConnectionError) as exc:
        store.health_check()

    assert "Did you map Docker -p 6333:6333?" in str(exc.value)


def test_ensure_collection_creates_new(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any, mock_embedder: Any) -> None:
    """Test collection creation when it doesn't exist."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_vectorstore.get_collections.return_value = SimpleNamespace(collections=[])
    mock_embedder.dim.return_value = 384

    store = QdrantVectorStore(client=mock_vectorstore)
    store.ensure_collection(mock_embedder)

    mock_vectorstore.recreate_collection.assert_called_once()
    call_args = mock_vectorstore.recreate_collection.call_args
    assert call_args[1]["collection_name"] == settings.qdrant_collection


def test_ensure_collection_already_exists(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test collection creation skipped when it already exists."""
    settings = Settings(qdrant_collection="test_collection")
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    from unittest.mock import MagicMock
    mock_embedder = MagicMock()
    mock_embedder.dim.return_value = 384

    existing_collection = SimpleNamespace(name="test_collection")
    mock_vectorstore.get_collections.return_value = SimpleNamespace(collections=[existing_collection])
    mock_vectorstore.get_collection.return_value = SimpleNamespace(
        config=SimpleNamespace(params=SimpleNamespace(payload_schema={"doc_id": "keyword"}))
    )

    store = QdrantVectorStore(client=mock_vectorstore)
    store.ensure_collection(mock_embedder)

    mock_vectorstore.recreate_collection.assert_not_called()


def test_upsert_points_success(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test successful point insertion."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    store = QdrantVectorStore(client=mock_vectorstore)

    vectors = [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
    payloads = [{"text": "chunk 1"}, {"text": "chunk 2"}]
    ids = ["id1", "id2"]

    store.upsert(vectors, payloads, ids)

    mock_vectorstore.upsert.assert_called_once()


def test_upsert_points_batch(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test batch upsert with multiple batches."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    store = QdrantVectorStore(client=mock_vectorstore)

    # Create more points than batch size
    batch_size = 10
    num_points = 25
    vectors = [[0.1] * 384 for _ in range(num_points)]
    payloads = [{"text": f"chunk {i}"} for i in range(num_points)]
    ids = [f"id{i}" for i in range(num_points)]

    store.upsert(vectors, payloads, ids, batch_size=batch_size)

    # Should be called 3 times: 10 + 10 + 5
    assert mock_vectorstore.upsert.call_count == 3


def test_search_basic(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test basic vector search."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_vectorstore.search.return_value = [
        SimpleNamespace(id="id1", score=0.95, payload={"text": "result 1"}),
        SimpleNamespace(id="id2", score=0.87, payload={"text": "result 2"}),
    ]

    store = QdrantVectorStore(client=mock_vectorstore)
    query_vector = [0.1] * 384

    results = store.search(query_vector, top_k=5)

    assert len(results) == 2
    assert results[0].score == 0.95
    mock_vectorstore.search.assert_called_once()


def test_search_with_filters(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test search with Qdrant filters."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    store = QdrantVectorStore(client=mock_vectorstore)
    query_vector = [0.1] * 384

    filters = {"must": [{"key": "doc_id", "match": {"value": "doc:test:1"}}]}
    store.search(query_vector, top_k=5, filters=filters)

    call_args = mock_vectorstore.search.call_args
    assert call_args[1]["query_filter"] is not None


def test_get_points_by_doc(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test retrieving all points for a document."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_records = [
        SimpleNamespace(id="id1", payload={"text": "chunk 1", "doc_id": "doc:test:1"}),
        SimpleNamespace(id="id2", payload={"text": "chunk 2", "doc_id": "doc:test:1"}),
    ]
    mock_vectorstore.scroll.return_value = (mock_records, None)

    store = QdrantVectorStore(client=mock_vectorstore)
    results = store.get_points_by_doc("doc:test:1")

    assert len(results) == 2
    mock_vectorstore.scroll.assert_called_once()


def test_delete_points_by_ids(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test point deletion by IDs."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    store = QdrantVectorStore(client=mock_vectorstore)
    deleted_count = store.delete_points_by_ids(["id1", "id2", "id3"])

    assert deleted_count == 3
    mock_vectorstore.delete.assert_called_once()


def test_delete_points_by_ids_empty_list(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test point deletion with empty list."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    store = QdrantVectorStore(client=mock_vectorstore)
    deleted_count = store.delete_points_by_ids([])

    assert deleted_count == 0
    mock_vectorstore.delete.assert_not_called()


def test_delete_points_by_doc(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test deletion of all points for a document."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_records = [
        SimpleNamespace(id="id1", payload={"doc_id": "doc:test:1"}),
        SimpleNamespace(id="id2", payload={"doc_id": "doc:test:1"}),
    ]
    mock_vectorstore.scroll.return_value = (mock_records, None)

    store = QdrantVectorStore(client=mock_vectorstore)
    deleted_count = store.delete_points_by_doc("doc:test:1")

    assert deleted_count == 2
    assert mock_vectorstore.delete.call_count == 1


def test_delete_points_by_doc_not_found(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test deletion when no points exist for document."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_vectorstore.scroll.return_value = ([], None)

    store = QdrantVectorStore(client=mock_vectorstore)
    deleted_count = store.delete_points_by_doc("doc:nonexistent")

    assert deleted_count == 0
    mock_vectorstore.delete.assert_not_called()


def test_list_collections(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test listing all collections."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_collections = SimpleNamespace(
        collections=[
            SimpleNamespace(name="collection1"),
            SimpleNamespace(name="collection2"),
        ]
    )
    mock_vectorstore.get_collections.return_value = mock_collections

    store = QdrantVectorStore(client=mock_vectorstore)
    result = store.list_collections()

    assert len(result.collections) == 2
    assert result.collections[0].name == "collection1"


def test_flush_collection(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test flushing all points from a collection."""
    settings = Settings(qdrant_collection="test_collection")
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_vectorstore.get_collection.return_value = SimpleNamespace(points_count=100)

    store = QdrantVectorStore(client=mock_vectorstore)
    deleted_count = store.flush_collection()

    assert deleted_count == 100
    mock_vectorstore.delete.assert_called_once()


def test_flush_collection_empty(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test flushing an empty collection."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_vectorstore.get_collection.return_value = SimpleNamespace(points_count=0)

    store = QdrantVectorStore(client=mock_vectorstore)
    deleted_count = store.flush_collection()

    assert deleted_count == 0
    mock_vectorstore.delete.assert_not_called()


def test_delete_collection(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test collection deletion."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    store = QdrantVectorStore(client=mock_vectorstore)
    result = store.delete_collection("test_collection")

    assert result is True
    mock_vectorstore.delete_collection.assert_called_once_with("test_collection")


def test_recreate_collection(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test collection recreation."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_vectorstore.get_collection.return_value = SimpleNamespace(
        config=SimpleNamespace(params=SimpleNamespace(payload_schema=None))
    )

    store = QdrantVectorStore(client=mock_vectorstore)
    result = store.recreate_collection("test_collection", vector_dim=384)

    assert result is True
    mock_vectorstore.recreate_collection.assert_called_once()


def test_get_collection_stats(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test getting collection statistics."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_info = SimpleNamespace(
        points_count=100,
        vectors_count=100,
        segments_count=1,
    )
    mock_vectorstore.get_collection.return_value = mock_info

    store = QdrantVectorStore(client=mock_vectorstore)
    result = store.get_collection_stats()

    assert result.points_count == 100
    assert result.vectors_count == 100


def test_debug_search(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test debug search with additional options."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_vectorstore.search.return_value = [
        SimpleNamespace(id="id1", score=0.95, payload={"text": "result 1"}),
    ]

    store = QdrantVectorStore(client=mock_vectorstore)
    query_vector = [0.1] * 384

    results = store.debug_search(query_vector, top_k=3, with_vectors=True)

    assert len(results) == 1
    call_args = mock_vectorstore.search.call_args
    assert call_args[1]["with_vectors"] is True


def test_list_points_no_filter(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test listing points without filters."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_records = [
        SimpleNamespace(id=f"id{i}", payload={"text": f"chunk {i}"})
        for i in range(10)
    ]
    mock_vectorstore.scroll.return_value = (mock_records, None)
    mock_vectorstore.get_collection.return_value = SimpleNamespace(points_count=50)

    store = QdrantVectorStore(client=mock_vectorstore)
    results, total = store.list_points(limit=10)

    assert len(results) == 10
    assert total == 50


def test_list_points_with_doc_filter(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test listing points filtered by document ID."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_records = [
        SimpleNamespace(id="id1", payload={"text": "chunk 1", "doc_id": "doc:test:1"}),
    ]
    mock_vectorstore.scroll.return_value = (mock_records, None)
    mock_vectorstore.get_collection.return_value = SimpleNamespace(points_count=1)

    store = QdrantVectorStore(client=mock_vectorstore)
    results, total = store.list_points(doc_id="doc:test:1", limit=10)

    assert len(results) == 1
    call_args = mock_vectorstore.scroll.call_args
    assert call_args[1]["scroll_filter"] is not None


def test_list_points_with_offset(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test listing points with pagination offset."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    # Create 15 mock records
    mock_records = [
        SimpleNamespace(id=f"id{i}", payload={"text": f"chunk {i}"})
        for i in range(15)
    ]
    mock_vectorstore.scroll.return_value = (mock_records, None)
    mock_vectorstore.get_collection.return_value = SimpleNamespace(points_count=50)

    store = QdrantVectorStore(client=mock_vectorstore)
    results, total = store.list_points(limit=5, offset=5)

    # Should return records 5-9 (5 records after skipping first 5)
    assert len(results) == 5
    assert results[0].id == "id5"


def test_get_point(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test retrieving a single point by ID."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_record = SimpleNamespace(id="id1", payload={"text": "chunk 1"})
    mock_vectorstore.retrieve.return_value = [mock_record]

    store = QdrantVectorStore(client=mock_vectorstore)
    result = store.get_point("id1")

    assert result is not None
    assert result.id == "id1"


def test_get_point_not_found(monkeypatch: pytest.MonkeyPatch, mock_vectorstore: Any) -> None:
    """Test retrieving a non-existent point."""
    settings = Settings()
    monkeypatch.setattr("vectorstore.qdrant_store.get_settings", lambda: settings)
    monkeypatch.setattr(QdrantVectorStore, "_config_logged", False, raising=False)

    mock_vectorstore.retrieve.return_value = []

    store = QdrantVectorStore(client=mock_vectorstore)
    result = store.get_point("nonexistent")

    assert result is None
