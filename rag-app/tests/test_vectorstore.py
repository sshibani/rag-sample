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
