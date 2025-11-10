from __future__ import annotations

from typing import Any, Dict, List, Optional

import grpc
import httpx
from qdrant_client import QdrantClient
from qdrant_client.http import models as rest

from config.settings import get_settings, validate_qdrant_config
from embeddings.base import Embeddings
from utils.logging import get_logger
from vectorstore.errors import VectorStoreConnectionError, VectorStoreError


LOGGER = get_logger("vectorstore")


class QdrantVectorStore:
    _config_logged = False

    def __init__(self, *, client: QdrantClient | None = None, collection_name: str | None = None) -> None:
        settings = get_settings()
        validate_qdrant_config(settings)

        self.settings = settings
        self.collection_name = collection_name or settings.qdrant_collection
        self.use_grpc = settings.qdrant_is_grpc
        self._target = (
            f"{settings.qdrant_host}:{settings.qdrant_grpc_port}"
            if self.use_grpc
            else settings.qdrant_rest_url
        )

        if not QdrantVectorStore._config_logged:
            LOGGER.info(
                "Qdrant config: mode=%s host=%s http_port=%s grpc_port=%s tls=%s collection=%s",
                settings.qdrant_mode,
                settings.qdrant_host,
                settings.qdrant_http_port,
                settings.qdrant_grpc_port,
                settings.qdrant_tls,
                self.collection_name,
            )
            QdrantVectorStore._config_logged = True

        if client is None:
            self.client = self._build_client()
        else:
            self.client = client

    def _build_client(self) -> QdrantClient:
        kwargs: Dict[str, Any]
        if self.use_grpc:
            kwargs = {
                "host": self.settings.qdrant_host,
                "grpc_port": self.settings.qdrant_grpc_port,
                "prefer_grpc": True,
                "https": self.settings.qdrant_tls,
                "timeout": self.settings.qdrant_timeout,
            }
        else:
            kwargs = {
                "url": self.settings.qdrant_rest_url,
                "prefer_grpc": False,
                "https": self.settings.qdrant_tls,
                "timeout": self.settings.qdrant_timeout,
            }

        if self.settings.qdrant_api_key:
            kwargs["api_key"] = self.settings.qdrant_api_key

        return QdrantClient(**kwargs)

    def health_check(self) -> rest.CollectionsResponse:
        try:
            return self.client.get_collections()
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error("perform health check", exc)
            raise

    def ensure_collection(self, embeddings: Embeddings) -> None:
        try:
            collection_info = self.client.get_collections()
            if any(col.name == self.collection_name for col in collection_info.collections):
                # Ensure doc_id payload index exists for fast filtering
                self._ensure_payload_index("doc_id")
                return
            vector_size = embeddings.dim()
            self.client.recreate_collection(
                collection_name=self.collection_name,
                vectors_config=rest.VectorParams(
                    size=vector_size,
                    distance=rest.Distance.COSINE,
                ),
            )
            # Create doc_id index on new collection
            self._ensure_payload_index("doc_id")
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error("ensure collection", exc)

    def upsert(
        self,
        vectors: List[List[float]],
        payloads: List[Dict[str, Any]],
        ids: List[str],
        *,
        batch_size: int = 256,
    ) -> None:
        points = list(zip(ids, vectors, payloads))
        for idx in range(0, len(points), batch_size):
            batch = points[idx : idx + batch_size]
            try:
                self.client.upsert(
                    collection_name=self.collection_name,
                    points=rest.Batch.construct(
                        ids=[pid for pid, _, _ in batch],
                        vectors=[vec for _, vec, _ in batch],
                        payloads=[payload for _, _, payload in batch],
                    ),
                )
            except Exception as exc:  # pragma: no cover - re-raised
                self._raise_vector_error("upsert vectors", exc)

    def search(
        self,
        query_vector: List[float],
        *,
        top_k: int,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[rest.ScoredPoint]:
        try:
            filter_obj = rest.Filter(**filters) if filters else None
            return self.client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=top_k,
                query_filter=filter_obj,
            )
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error("search collection", exc)

    def scroll_all_points(
        self,
        *,
        collection_name: Optional[str] = None,
        filters: Optional[Dict[str, Any]] = None,
        with_vectors: bool = False,
        batch_size: int = 1000,
    ) -> List[rest.Record]:
        """
        Scroll through all points in a collection.

        Args:
            collection_name: Collection to scroll (defaults to self.collection_name)
            filters: Optional Qdrant filter dict
            with_vectors: Include vector data in response
            batch_size: Number of points to fetch per scroll request

        Returns:
            List of all Record objects
        """
        target_collection = collection_name or self.collection_name
        all_records: List[rest.Record] = []

        try:
            filter_obj = rest.Filter(**filters) if filters else None
            offset = None

            while True:
                records, next_offset = self.client.scroll(
                    collection_name=target_collection,
                    scroll_filter=filter_obj,
                    limit=batch_size,
                    offset=offset,
                    with_payload=True,
                    with_vectors=with_vectors,
                )

                all_records.extend(records)

                if next_offset is None or not records:
                    break

                offset = next_offset

            LOGGER.debug("Scrolled %d points from collection '%s'", len(all_records), target_collection)
            return all_records
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error(f"scroll all points from '{target_collection}'", exc)

    def get_points_by_doc(
        self,
        doc_id: str,
        *,
        select_payload: List[str] | None = None,
        with_vectors: bool = False,
    ) -> List[rest.Record]:
        """
        Retrieve all points for a specific document.

        Args:
            doc_id: Document ID to filter by
            select_payload: List of payload fields to return (None = all)
            with_vectors: Include vector data in response

        Returns:
            List of Record objects with id, payload, and optionally vectors
        """
        try:
            filter_obj = rest.Filter(
                must=[rest.FieldCondition(key="doc_id", match=rest.MatchValue(value=doc_id))]
            )

            records, _ = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filter_obj,
                limit=10000,  # Max points per document
                with_payload=True if select_payload is None else select_payload,
                with_vectors=with_vectors,
            )
            return records
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error("get points by doc_id", exc)

    def delete_points_by_ids(self, ids: List[str]) -> int:
        """
        Delete points by their IDs.

        Args:
            ids: List of point IDs to delete

        Returns:
            Number of points deleted
        """
        if not ids:
            return 0

        try:
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=rest.PointIdsList(points=ids),
            )
            return len(ids)
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error("delete points by IDs", exc)

    def delete_points_by_doc(self, doc_id: str) -> int:
        """
        Delete all points belonging to a document.

        Args:
            doc_id: Document ID to delete

        Returns:
            Number of points deleted (estimated)
        """
        try:
            # First count how many points exist
            existing = self.get_points_by_doc(doc_id, select_payload=["doc_id"], with_vectors=False)
            count = len(existing)

            if count == 0:
                return 0

            # Delete using filter
            filter_obj = rest.Filter(
                must=[rest.FieldCondition(key="doc_id", match=rest.MatchValue(value=doc_id))]
            )
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=rest.FilterSelector(filter=filter_obj),
            )
            return count
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error("delete points by doc_id", exc)

    def list_collections(self) -> rest.CollectionsResponse:
        """
        List all collections in the Qdrant instance.

        Returns:
            CollectionsResponse with collection names and metadata
        """
        try:
            return self.client.get_collections()
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error("list collections", exc)

    def flush_collection(self, collection_name: str | None = None) -> int:
        """
        Delete all points in a collection while keeping the schema.

        Args:
            collection_name: Collection to flush (defaults to self.collection_name)

        Returns:
            Estimated number of points deleted
        """
        target_collection = collection_name or self.collection_name
        try:
            # Get current count
            collection_info = self.client.get_collection(target_collection)
            points_count = collection_info.points_count or 0

            # Delete all points using empty filter (matches all)
            if points_count > 0:
                self.client.delete(
                    collection_name=target_collection,
                    points_selector=rest.FilterSelector(filter=rest.Filter()),
                )

            LOGGER.info("Flushed collection '%s': deleted ~%d points", target_collection, points_count)
            return points_count
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error(f"flush collection '{target_collection}'", exc)

    def delete_collection(self, collection_name: str) -> bool:
        """
        Delete an entire collection (schema + data).

        Args:
            collection_name: Name of collection to delete

        Returns:
            True if deleted successfully
        """
        try:
            self.client.delete_collection(collection_name)
            LOGGER.info("Deleted collection '%s'", collection_name)
            return True
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error(f"delete collection '{collection_name}'", exc)

    def recreate_collection(self, collection_name: str, vector_dim: int) -> bool:
        """
        Recreate a collection with the specified vector dimension.

        Args:
            collection_name: Name of collection to recreate
            vector_dim: Vector dimension for embeddings

        Returns:
            True if recreated successfully
        """
        try:
            self.client.recreate_collection(
                collection_name=collection_name,
                vectors_config=rest.VectorParams(
                    size=vector_dim,
                    distance=rest.Distance.COSINE,
                ),
            )
            # Create doc_id index on new collection
            store = QdrantVectorStore(client=self.client, collection_name=collection_name)
            store._ensure_payload_index("doc_id")

            LOGGER.info("Recreated collection '%s' with vector_dim=%d", collection_name, vector_dim)
            return True
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error(f"recreate collection '{collection_name}'", exc)

    def get_collection_stats(self, collection_name: str | None = None) -> rest.CollectionInfo:
        """
        Get detailed statistics for a collection.

        Args:
            collection_name: Collection name (defaults to self.collection_name)

        Returns:
            CollectionInfo with vectors_count, segments, indexes, config
        """
        target_collection = collection_name or self.collection_name
        try:
            return self.client.get_collection(target_collection)
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error(f"get stats for collection '{target_collection}'", exc)

    def debug_search(
        self,
        query_vector: List[float],
        *,
        top_k: int = 5,
        filters: Optional[Dict[str, Any]] = None,
        with_payload: bool = True,
        with_vectors: bool = False,
    ) -> List[rest.ScoredPoint]:
        """
        Perform a debug search (same as search but with more control).

        Args:
            query_vector: Query embedding vector
            top_k: Number of results to return
            filters: Optional Qdrant filter dict
            with_payload: Include payload in results
            with_vectors: Include vector data in results

        Returns:
            List of ScoredPoint results
        """
        try:
            filter_obj = rest.Filter(**filters) if filters else None
            return self.client.search(
                collection_name=self.collection_name,
                query_vector=query_vector,
                limit=top_k,
                query_filter=filter_obj,
                with_payload=with_payload,
                with_vectors=with_vectors,
            )
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error("debug search", exc)

    def list_points(
        self,
        *,
        doc_id: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
        with_vectors: bool = False,
    ) -> tuple[List[rest.Record], int]:
        """
        List points with pagination and optional filtering.

        Args:
            doc_id: Optional document ID to filter by
            limit: Maximum number of points to return
            offset: Offset for pagination (NOT directly supported by scroll)
            with_vectors: Include vector data in results

        Returns:
            Tuple of (records, total_count)
        """
        try:
            # Build filter if doc_id provided
            filter_obj = None
            if doc_id:
                filter_obj = rest.Filter(
                    must=[rest.FieldCondition(key="doc_id", match=rest.MatchValue(value=doc_id))]
                )

            # Use scroll API for pagination
            # Note: Qdrant scroll doesn't support offset directly, so we fetch more and slice
            records, next_offset = self.client.scroll(
                collection_name=self.collection_name,
                scroll_filter=filter_obj,
                limit=limit + offset,  # Fetch extra to handle offset
                with_payload=True,
                with_vectors=with_vectors,
            )

            # Apply offset manually
            paginated_records = records[offset : offset + limit]

            # Get total count for this filter
            collection_info = self.client.get_collection(self.collection_name)
            total_count = collection_info.points_count or 0

            return paginated_records, total_count
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error("list points", exc)

    def get_point(self, point_id: str, *, with_vectors: bool = False) -> Optional[rest.Record]:
        """
        Retrieve a single point by its ID.

        Args:
            point_id: Point ID to retrieve
            with_vectors: Include vector data in response

        Returns:
            Record if found, None otherwise
        """
        try:
            result = self.client.retrieve(
                collection_name=self.collection_name,
                ids=[point_id],
                with_payload=True,
                with_vectors=with_vectors,
            )
            return result[0] if result else None
        except Exception as exc:  # pragma: no cover - re-raised
            self._raise_vector_error(f"get point '{point_id}'", exc)

    def _ensure_payload_index(self, field_name: str) -> None:
        """
        Create a payload index for faster filtering (idempotent).

        Args:
            field_name: Payload field to index
        """
        try:
            # Check if index already exists
            collection_info = self.client.get_collection(self.collection_name)
            # payload_schema is a direct attribute of CollectionInfo
            if collection_info.payload_schema and field_name in collection_info.payload_schema:
                LOGGER.debug("Payload index for '%s' already exists", field_name)
                return

            # Create keyword index for string fields
            self.client.create_payload_index(
                collection_name=self.collection_name,
                field_name=field_name,
                field_schema=rest.PayloadSchemaType.KEYWORD,
            )
            LOGGER.info("Created payload index for '%s'", field_name)
        except Exception as exc:
            # Don't fail on index creation errors (non-critical)
            LOGGER.warning("Failed to create payload index for '%s': %s", field_name, exc)

    def _connection_suggestion(self) -> str:
        port = self.settings.qdrant_grpc_port if self.use_grpc else self.settings.qdrant_http_port
        if self.settings.qdrant_host in {"localhost", "127.0.0.1"}:
            return f"Did you map Docker -p {port}:{port}?"
        return "Check network access and firewall rules."

    def _raise_vector_error(self, operation: str, exc: Exception) -> None:
        mode = "grpc" if self.use_grpc else "rest"
        suggestion = self._connection_suggestion()
        LOGGER.error(
            "Qdrant %s failed (mode=%s target=%s): %s. %s",
            operation,
            mode,
            self._target,
            exc,
            suggestion,
            exc_info=True,
        )
        connection_errors = (grpc.RpcError, httpx.HTTPError, ConnectionError, TimeoutError)
        message = f"Unable to {operation}: {exc}"
        if suggestion:
            message = f"{message}. {suggestion}"
        if isinstance(exc, connection_errors):
            raise VectorStoreConnectionError(message) from exc
        raise VectorStoreError(message) from exc
