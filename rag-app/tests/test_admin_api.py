"""Tests for admin API endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from qdrant_client.http import models as rest

from api import admin, server
from config.settings import Settings, get_settings
from vectorstore.errors import VectorStoreError


# Fixtures for mock Qdrant responses


class MockCollectionDescription:
    """Mock Qdrant CollectionDescription."""

    def __init__(self, name: str, vectors_count: int = 0, status: str = "green"):
        self.name = name
        self.vectors_count = vectors_count
        self.status = MockStatus(status)


class MockStatus:
    """Mock status with value attribute."""

    def __init__(self, value: str):
        self.value = value


class MockCollectionsResponse:
    """Mock Qdrant CollectionsResponse."""

    def __init__(self, collections: List[MockCollectionDescription]):
        self.collections = collections


class MockVectorParams:
    """Mock Qdrant VectorParams."""

    def __init__(self, size: int = 1536, distance: str = "Cosine"):
        self.size = size
        self.distance = MockStatus(distance)


class MockParams:
    """Mock collection params."""

    def __init__(self, vectors: Optional[MockVectorParams] = None):
        self.vectors = vectors or MockVectorParams()


class MockConfig:
    """Mock collection config."""

    def __init__(self):
        self.params = MockParams()


class MockCollectionInfo:
    """Mock Qdrant CollectionInfo."""

    def __init__(
        self,
        name: str = "test_collection",
        vectors_count: int = 100,
        points_count: int = 100,
        segments_count: int = 1,
        indexed_vectors_count: int = 100,
        status: str = "green",
        optimizer_status: str = "ok",
    ):
        self.name = name
        self.vectors_count = vectors_count
        self.points_count = points_count
        self.segments_count = segments_count
        self.indexed_vectors_count = indexed_vectors_count
        self.status = MockStatus(status)
        self.optimizer_status = MockStatus(optimizer_status)
        self.config = MockConfig()


class MockRecord:
    """Mock Qdrant Record."""

    def __init__(
        self,
        point_id: str,
        payload: Optional[Dict[str, Any]] = None,
        vector: Optional[List[float]] = None,
    ):
        self.id = point_id
        self.payload = payload or {}
        self.vector = vector


class MockScoredPoint:
    """Mock Qdrant ScoredPoint."""

    def __init__(
        self,
        point_id: str,
        score: float,
        payload: Optional[Dict[str, Any]] = None,
        vector: Optional[List[float]] = None,
    ):
        self.id = point_id
        self.score = score
        self.payload = payload
        self.vector = vector


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(server.app)


# Collection Management Tests


@patch("api.admin.QdrantVectorStore")
def test_list_collections_success(mock_store_class, client):
    """Test listing collections returns proper format."""
    collections = MockCollectionsResponse(
        [
            MockCollectionDescription("docs", vectors_count=100, status="green"),
            MockCollectionDescription("test", vectors_count=50, status="green"),
        ]
    )
    mock_store = MagicMock()
    mock_store.list_collections.return_value = collections
    mock_store_class.return_value = mock_store

    response = client.get("/admin/collections")
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 2
    assert data[0]["name"] == "docs"
    assert data[0]["vectorsCount"] == 100
    assert data[0]["status"] == "green"


@patch("api.admin.get_settings")
def test_list_collections_disabled_admin(mock_settings, client):
    """Test list collections returns 403 when admin API disabled."""
    settings = Settings(admin_api_enabled=False)
    mock_settings.return_value = settings

    response = client.get("/admin/collections")
    assert response.status_code == 403
    assert "Admin API is disabled" in response.json()["detail"]


@patch("api.admin.QdrantVectorStore")
def test_list_collections_vector_store_error(mock_store_class, client):
    """Test list collections handles vector store errors."""
    mock_store = MagicMock()
    mock_store.list_collections.side_effect = VectorStoreError("Connection failed")
    mock_store_class.return_value = mock_store

    response = client.get("/admin/collections")
    assert response.status_code == 500
    assert "Connection failed" in response.json()["detail"]


@patch("api.admin.QdrantVectorStore")
def test_flush_collection_default(mock_store_class, client):
    """Test flushing default collection."""
    mock_store = MagicMock()
    mock_store.flush_collection.return_value = 42
    mock_store_class.return_value = mock_store

    response = client.post("/admin/collections/flush", json={})
    assert response.status_code == 200
    data = response.json()
    assert data["deleted"] == 42
    assert "collection" in data


@patch("api.admin.QdrantVectorStore")
def test_flush_collection_specific(mock_store_class, client):
    """Test flushing a specific named collection."""
    mock_store = MagicMock()
    mock_store.flush_collection.return_value = 100
    mock_store_class.return_value = mock_store

    response = client.post("/admin/collections/flush", json={"collection": "test_docs"})
    assert response.status_code == 200
    data = response.json()
    assert data["collection"] == "test_docs"
    assert data["deleted"] == 100


@patch("api.admin.get_settings")
def test_flush_collection_disabled_admin(mock_settings, client):
    """Test flush returns 403 when admin API disabled."""
    settings = Settings(admin_api_enabled=False)
    mock_settings.return_value = settings

    response = client.post("/admin/collections/flush", json={})
    assert response.status_code == 403


@patch("api.admin.QdrantVectorStore")
def test_delete_collection_success(mock_store_class, client):
    """Test deleting a collection."""
    mock_store = MagicMock()
    mock_store.delete_collection.return_value = True
    mock_store_class.return_value = mock_store

    response = client.delete("/admin/collections/old_docs")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "old_docs"
    assert data["deleted"] is True


@patch("api.admin.QdrantVectorStore")
def test_delete_collection_error_handling(mock_store_class, client):
    """Test delete collection handles errors."""
    mock_store = MagicMock()
    mock_store.delete_collection.side_effect = VectorStoreError("Collection not found")
    mock_store_class.return_value = mock_store

    response = client.delete("/admin/collections/nonexistent")
    assert response.status_code == 500
    assert "Collection not found" in response.json()["detail"]


@patch("api.admin.OpenAIEmbedder")
@patch("api.admin.QdrantVectorStore")
def test_recreate_collection_success(mock_store_class, mock_embedder_class, client):
    """Test recreating a collection with vector dimension."""
    mock_store = MagicMock()
    mock_store.recreate_collection.return_value = True
    mock_store_class.return_value = mock_store

    mock_embedder = MagicMock()
    mock_embedder.dim.return_value = 1536
    mock_embedder_class.return_value = mock_embedder

    response = client.post("/admin/collections/docs/recreate")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "docs"
    assert data["recreated"] is True
    assert data["vectorDim"] == 1536


@patch("api.admin.get_settings")
def test_recreate_collection_disabled_admin(mock_settings, client):
    """Test recreate returns 403 when admin API disabled."""
    settings = Settings(admin_api_enabled=False)
    mock_settings.return_value = settings

    response = client.post("/admin/collections/docs/recreate")
    assert response.status_code == 403


@patch("api.admin.QdrantVectorStore")
def test_get_collection_stats_success(mock_store_class, client):
    """Test getting detailed collection statistics."""
    collection_info = MockCollectionInfo(
        name="docs",
        vectors_count=250,
        points_count=250,
        segments_count=2,
        indexed_vectors_count=250,
        status="green",
        optimizer_status="ok",
    )
    mock_store = MagicMock()
    mock_store.get_collection_stats.return_value = collection_info
    mock_store_class.return_value = mock_store

    response = client.get("/admin/collections/docs/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "docs"
    assert data["vectorsCount"] == 250
    assert data["pointsCount"] == 250
    assert data["segmentsCount"] == 2
    assert data["status"] == "green"
    assert data["vectorDim"] == 1536


@patch("api.admin.get_settings")
def test_get_collection_stats_disabled_admin(mock_settings, client):
    """Test stats returns 403 when admin API disabled."""
    settings = Settings(admin_api_enabled=False)
    mock_settings.return_value = settings

    response = client.get("/admin/collections/docs/stats")
    assert response.status_code == 403


# Debug Query Tests


@patch("api.admin.OpenAIEmbedder")
@patch("api.admin.QdrantVectorStore")
def test_debug_query_basic(mock_store_class, mock_embedder_class, client):
    """Test debug query with default parameters."""
    mock_results = [
        MockScoredPoint(
            point_id="doc1:0",
            score=0.95,
            payload={"text": "Test content", "doc_id": "doc1"},
        ),
        MockScoredPoint(
            point_id="doc2:0",
            score=0.85,
            payload={"text": "More content", "doc_id": "doc2"},
        ),
    ]
    mock_store = MagicMock()
    mock_store.debug_search.return_value = mock_results
    mock_store_class.return_value = mock_store

    mock_embedder = MagicMock()
    mock_embedder.embed_query.return_value = [0.1] * 1536
    mock_embedder_class.return_value = mock_embedder

    response = client.post("/admin/query", json={"query": "test question"})
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 2
    assert data["items"][0]["id"] == "doc1:0"
    assert data["items"][0]["score"] == 0.95
    assert "tookMs" in data


@patch("api.admin.OpenAIEmbedder")
@patch("api.admin.QdrantVectorStore")
def test_debug_query_with_filters(mock_store_class, mock_embedder_class, client):
    """Test debug query with filters applied."""
    mock_results = [
        MockScoredPoint(
            point_id="doc1:0",
            score=0.95,
            payload={"text": "Filtered content", "doc_id": "doc1", "category": "tech"},
        )
    ]
    mock_store = MagicMock()
    mock_store.debug_search.return_value = mock_results
    mock_store_class.return_value = mock_store

    mock_embedder = MagicMock()
    mock_embedder.embed_query.return_value = [0.1] * 1536
    mock_embedder_class.return_value = mock_embedder

    response = client.post(
        "/admin/query",
        json={
            "query": "test",
            "topK": 10,
            "filters": {"category": "tech"},
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["payload"]["category"] == "tech"


@patch("api.admin.OpenAIEmbedder")
@patch("api.admin.QdrantVectorStore")
def test_debug_query_include_payload(mock_store_class, mock_embedder_class, client):
    """Test debug query returns payload when requested."""
    mock_results = [
        MockScoredPoint(
            point_id="doc1:0",
            score=0.95,
            payload={"text": "Content", "doc_id": "doc1"},
        )
    ]
    mock_store = MagicMock()
    mock_store.debug_search.return_value = mock_results
    mock_store_class.return_value = mock_store

    mock_embedder = MagicMock()
    mock_embedder.embed_query.return_value = [0.1] * 1536
    mock_embedder_class.return_value = mock_embedder

    response = client.post("/admin/query", json={"query": "test", "includePayload": True})
    assert response.status_code == 200
    data = response.json()
    assert data["items"][0]["payload"] is not None
    assert "doc_id" in data["items"][0]["payload"]


@patch("api.admin.OpenAIEmbedder")
@patch("api.admin.QdrantVectorStore")
def test_debug_query_include_vectors(mock_store_class, mock_embedder_class, client):
    """Test debug query returns vectors when requested."""
    mock_results = [
        MockScoredPoint(
            point_id="doc1:0",
            score=0.95,
            payload={"text": "Content"},
            vector=[0.1, 0.2, 0.3],
        )
    ]
    mock_store = MagicMock()
    mock_store.debug_search.return_value = mock_results
    mock_store_class.return_value = mock_store

    mock_embedder = MagicMock()
    mock_embedder.embed_query.return_value = [0.1] * 1536
    mock_embedder_class.return_value = mock_embedder

    response = client.post("/admin/query", json={"query": "test", "includeVector": True})
    assert response.status_code == 200
    data = response.json()
    assert data["items"][0]["vector"] is not None
    assert len(data["items"][0]["vector"]) == 3


@patch("api.admin.get_settings")
def test_debug_query_disabled_admin(mock_settings, client):
    """Test debug query returns 403 when admin API disabled."""
    settings = Settings(admin_api_enabled=False)
    mock_settings.return_value = settings

    response = client.post("/admin/query", json={"query": "test"})
    assert response.status_code == 403


@patch("api.admin.OpenAIEmbedder")
@patch("api.admin.QdrantVectorStore")
def test_debug_query_error_handling(mock_store_class, mock_embedder_class, client):
    """Test debug query handles vector store errors."""
    mock_store = MagicMock()
    mock_store.debug_search.side_effect = VectorStoreError("Search failed")
    mock_store_class.return_value = mock_store

    mock_embedder = MagicMock()
    mock_embedder.embed_query.return_value = [0.1] * 1536
    mock_embedder_class.return_value = mock_embedder

    response = client.post("/admin/query", json={"query": "test"})
    assert response.status_code == 500
    assert "Search failed" in response.json()["detail"]


# Document Management Tests


@patch("api.admin.QdrantVectorStore")
def test_list_docs_no_filter(mock_store_class, client):
    """Test listing all docs with pagination."""
    mock_records = [
        MockRecord(
            point_id="doc1:0",
            payload={"text": "Content 1", "doc_id": "doc1"},
            vector=[0.1] * 1536,
        ),
        MockRecord(
            point_id="doc2:0",
            payload={"text": "Content 2", "doc_id": "doc2"},
            vector=[0.2] * 1536,
        ),
    ]
    mock_store = MagicMock()
    mock_store.list_points.return_value = (mock_records, 100)
    mock_store_class.return_value = mock_store

    response = client.get("/admin/docs?limit=50&offset=0")
    assert response.status_code == 200
    data = response.json()
    assert len(data["points"]) == 2
    assert data["total"] == 100
    assert data["limit"] == 50
    assert data["offset"] == 0


@patch("api.admin.QdrantVectorStore")
def test_list_docs_filter_by_doc_id(mock_store_class, client):
    """Test filtering documents by doc_id."""
    mock_records = [
        MockRecord(
            point_id="doc1:0",
            payload={"text": "Content", "doc_id": "doc1"},
        ),
        MockRecord(
            point_id="doc1:1",
            payload={"text": "More content", "doc_id": "doc1"},
        ),
    ]
    mock_store = MagicMock()
    mock_store.list_points.return_value = (mock_records, 2)
    mock_store_class.return_value = mock_store

    response = client.get("/admin/docs?docId=doc1")
    assert response.status_code == 200
    data = response.json()
    assert len(data["points"]) == 2
    assert data["total"] == 2


@patch("api.admin.QdrantVectorStore")
def test_list_docs_pagination(mock_store_class, client):
    """Test pagination works correctly."""
    mock_records = [MockRecord(point_id=f"doc{i}:0", payload={"doc_id": f"doc{i}"}) for i in range(10)]
    mock_store = MagicMock()
    mock_store.list_points.return_value = (mock_records, 100)
    mock_store_class.return_value = mock_store

    response = client.get("/admin/docs?limit=10&offset=20")
    assert response.status_code == 200
    data = response.json()
    assert data["limit"] == 10
    assert data["offset"] == 20


@patch("api.admin.QdrantVectorStore")
def test_list_docs_returns_total(mock_store_class, client):
    """Test that total count is included in response."""
    mock_store = MagicMock()
    mock_store.list_points.return_value = ([], 42)
    mock_store_class.return_value = mock_store

    response = client.get("/admin/docs")
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 42


@patch("api.admin.get_settings")
def test_list_docs_disabled_admin(mock_settings, client):
    """Test list docs returns 403 when admin API disabled."""
    settings = Settings(admin_api_enabled=False)
    mock_settings.return_value = settings

    response = client.get("/admin/docs")
    assert response.status_code == 403


@patch("api.admin.QdrantVectorStore")
def test_delete_doc_success(mock_store_class, client):
    """Test deleting all points for a document."""
    mock_store = MagicMock()
    mock_store.delete_points_by_doc.return_value = 5
    mock_store_class.return_value = mock_store

    response = client.delete("/admin/docs/doc123")
    assert response.status_code == 200
    data = response.json()
    assert data["docId"] == "doc123"
    assert data["deleted"] == 5


@patch("api.admin.QdrantVectorStore")
def test_delete_doc_not_found(mock_store_class, client):
    """Test deleting a non-existent document returns 0."""
    mock_store = MagicMock()
    mock_store.delete_points_by_doc.return_value = 0
    mock_store_class.return_value = mock_store

    response = client.delete("/admin/docs/nonexistent")
    assert response.status_code == 200
    data = response.json()
    assert data["deleted"] == 0


@patch("api.admin.get_settings")
def test_delete_doc_disabled_admin(mock_settings, client):
    """Test delete doc returns 403 when admin API disabled."""
    settings = Settings(admin_api_enabled=False)
    mock_settings.return_value = settings

    response = client.delete("/admin/docs/doc123")
    assert response.status_code == 403


# Point Inspection Tests


@patch("api.admin.QdrantVectorStore")
def test_get_point_success(mock_store_class, client):
    """Test getting a point with payload."""
    mock_record = MockRecord(
        point_id="doc1:0",
        payload={"text": "Content", "doc_id": "doc1"},
    )
    mock_store = MagicMock()
    mock_store.get_point.return_value = mock_record
    mock_store_class.return_value = mock_store

    response = client.get("/admin/points/doc1:0")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == "doc1:0"
    assert "payload" in data
    assert data["payload"]["doc_id"] == "doc1"


@patch("api.admin.QdrantVectorStore")
def test_get_point_with_vectors(mock_store_class, client):
    """Test getting a point with vectors included."""
    mock_record = MockRecord(
        point_id="doc1:0",
        payload={"text": "Content"},
        vector=[0.1, 0.2, 0.3],
    )
    mock_store = MagicMock()
    mock_store.get_point.return_value = mock_record
    mock_store_class.return_value = mock_store

    response = client.get("/admin/points/doc1:0?withVectors=true")
    assert response.status_code == 200
    data = response.json()
    assert data["vector"] is not None
    assert len(data["vector"]) == 3


@patch("api.admin.QdrantVectorStore")
def test_get_point_not_found(mock_store_class, client):
    """Test getting a non-existent point returns 404."""
    mock_store = MagicMock()
    mock_store.get_point.return_value = None
    mock_store_class.return_value = mock_store

    response = client.get("/admin/points/nonexistent")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"]


@patch("api.admin.get_settings")
def test_get_point_disabled_admin(mock_settings, client):
    """Test get point returns 403 when admin API disabled."""
    settings = Settings(admin_api_enabled=False)
    mock_settings.return_value = settings

    response = client.get("/admin/points/doc1:0")
    assert response.status_code == 403
