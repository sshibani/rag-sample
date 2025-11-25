"""Build knowledge graph from document chunks."""

from __future__ import annotations

import threading
from typing import Dict, Optional, Sequence

from config.settings import get_settings
from data.chunkers import Chunk
from graph.entity_extractor import get_entity_extractor
from graph.errors import GraphQueryError
from graph.neo4j_client import execute_write
from graph.schema import ensure_schema
from graph.types import ChunkEntities, DocumentNode, GraphBuildResult
from utils.logging import get_logger

LOGGER = get_logger("graph_builder")


class KnowledgeGraphBuilder:
    """
    Build knowledge graph from document chunks.

    Responsibilities:
    - Extract entities from chunks
    - Create Document, Chunk, Entity nodes
    - Create HAS_CHUNK and MENTIONS relationships
    - Deduplicate entities by (normalized_name, type)
    - Batch operations for performance
    """

    def __init__(self, batch_size: Optional[int] = None):
        settings = get_settings()
        self.batch_size = batch_size or settings.graph_batch_size
        self.entity_extractor = get_entity_extractor()
        self._schema_ensured = False

    def _ensure_schema(self) -> None:
        """Ensure schema exists (once per instance)."""
        if not self._schema_ensured:
            ensure_schema()
            self._schema_ensured = True

    def _create_document_node(self, doc: DocumentNode) -> None:
        """Create or update a document node."""
        query = """
        MERGE (d:Document {doc_id: $doc_id})
        SET d.file_name = $file_name,
            d.file_hash = $file_hash,
            d.source = $source,
            d.ingest_time = $ingest_time
        """
        execute_write(
            query,
            {
                "doc_id": doc.doc_id,
                "file_name": doc.file_name,
                "file_hash": doc.file_hash,
                "source": doc.source,
                "ingest_time": doc.ingest_time,
            },
        )

    def _create_chunk_with_relationship(
        self,
        chunk_uuid: str,
        doc_id: str,
        chunk_id: int,
        text_preview: str,
        chunk_hash: Optional[str] = None,
    ) -> None:
        """Create chunk node and HAS_CHUNK relationship to document."""
        query = """
        MATCH (d:Document {doc_id: $doc_id})
        MERGE (c:Chunk {chunk_uuid: $chunk_uuid})
        SET c.doc_id = $doc_id,
            c.chunk_id = $chunk_id,
            c.text_preview = $text_preview,
            c.chunk_hash = $chunk_hash
        MERGE (d)-[r:HAS_CHUNK]->(c)
        SET r.position = $chunk_id
        """
        execute_write(
            query,
            {
                "chunk_uuid": chunk_uuid,
                "doc_id": doc_id,
                "chunk_id": chunk_id,
                "text_preview": text_preview,
                "chunk_hash": chunk_hash,
            },
        )

    def _create_entity_with_mention(
        self,
        chunk_uuid: str,
        entity_name: str,
        entity_type: str,
        normalized_name: str,
    ) -> Dict[str, int]:
        """Create entity node and MENTIONS relationship."""
        query = """
        MATCH (c:Chunk {chunk_uuid: $chunk_uuid})
        MERGE (e:Entity {normalized_name: $normalized_name, type: $type})
        ON CREATE SET e.name = $name
        MERGE (c)-[r:MENTIONS]->(e)
        ON CREATE SET r.count = 1
        ON MATCH SET r.count = r.count + 1
        RETURN
            CASE WHEN e.name = $name THEN 1 ELSE 0 END as created
        """
        result = execute_write(
            query,
            {
                "chunk_uuid": chunk_uuid,
                "name": entity_name,
                "type": entity_type,
                "normalized_name": normalized_name,
            },
        )
        return result

    def _process_chunk_entities(
        self, chunk_entities: ChunkEntities
    ) -> Dict[str, int]:
        """Process entities for a single chunk."""
        stats = {"entities_created": 0, "mentions_created": 0}

        for entity in chunk_entities.entities:
            try:
                result = self._create_entity_with_mention(
                    chunk_uuid=chunk_entities.chunk_uuid,
                    entity_name=entity.name,
                    entity_type=entity.type,
                    normalized_name=entity.normalized_name,
                )
                stats["mentions_created"] += result.get("relationships_created", 0)
            except GraphQueryError as exc:
                LOGGER.warning(
                    "Failed to create entity %s: %s", entity.name, exc
                )

        return stats

    def build_from_chunks(
        self,
        chunks: Sequence[Chunk],
        doc_metadata: Optional[Dict[str, DocumentNode]] = None,
    ) -> GraphBuildResult:
        """
        Build knowledge graph from chunks.

        Args:
            chunks: Sequence of Chunk objects from ingestion
            doc_metadata: Optional pre-built document metadata (doc_id -> DocumentNode)

        Returns:
            GraphBuildResult with statistics
        """
        settings = get_settings()
        if not settings.neo4j_enabled:
            LOGGER.info("Neo4j disabled, skipping graph build")
            return GraphBuildResult()

        if not settings.graph_entity_extraction_enabled:
            LOGGER.info("Graph entity extraction disabled, skipping")
            return GraphBuildResult()

        self._ensure_schema()

        result = GraphBuildResult()
        doc_ids_seen: set = set()

        LOGGER.info("Building graph from %d chunks", len(chunks))

        for chunk in chunks:
            try:
                doc_id = chunk.metadata.get("doc_id", "")
                chunk_id = int(chunk.metadata.get("chunk_id", 0))

                if doc_id and doc_id not in doc_ids_seen:
                    doc_node = DocumentNode(
                        doc_id=doc_id,
                        file_name=str(chunk.metadata.get("file_name", "")),
                        file_hash=str(chunk.metadata.get("file_hash", "")),
                        source=str(chunk.metadata.get("source", "")),
                        ingest_time=str(chunk.metadata.get("ingest_time", "")),
                    )
                    self._create_document_node(doc_node)
                    doc_ids_seen.add(doc_id)
                    result.documents_created += 1

                chunk_entities = self.entity_extractor.extract_from_chunk(
                    chunk_uuid=chunk.id,
                    doc_id=doc_id,
                    chunk_id=chunk_id,
                    text=chunk.text,
                )

                self._create_chunk_with_relationship(
                    chunk_uuid=chunk.id,
                    doc_id=doc_id,
                    chunk_id=chunk_id,
                    text_preview=chunk_entities.text_preview,
                    chunk_hash=str(chunk.metadata.get("chunk_hash", "")),
                )
                result.chunks_created += 1

                entity_stats = self._process_chunk_entities(chunk_entities)
                result.mentions_created += entity_stats.get("mentions_created", 0)
                result.entities_created += len(chunk_entities.entities)

            except Exception as exc:
                LOGGER.error("Failed to process chunk %s: %s", chunk.id, exc)
                result.errors.append(f"Chunk {chunk.id}: {exc}")

        LOGGER.info(
            "Graph build complete: %d docs, %d chunks, %d entities, %d mentions, %d errors",
            result.documents_created,
            result.chunks_created,
            result.entities_created,
            result.mentions_created,
            len(result.errors),
        )

        return result

    def delete_document(self, doc_id: str) -> Dict[str, int]:
        """
        Delete a document and its chunks from the graph.

        Note: Does NOT delete entities (they may be referenced by other chunks).
        """
        query = """
        MATCH (d:Document {doc_id: $doc_id})
        OPTIONAL MATCH (d)-[:HAS_CHUNK]->(c:Chunk)
        DETACH DELETE d, c
        RETURN count(DISTINCT d) as docs_deleted, count(DISTINCT c) as chunks_deleted
        """
        result = execute_write(query, {"doc_id": doc_id})
        LOGGER.info("Deleted doc_id=%s from graph", doc_id)
        return result


_builder: Optional[KnowledgeGraphBuilder] = None
_builder_lock = threading.Lock()


def get_graph_builder() -> KnowledgeGraphBuilder:
    """Get or create the graph builder singleton (thread-safe)."""
    global _builder
    if _builder is None:
        with _builder_lock:
            # Double-check after acquiring lock
            if _builder is None:
                _builder = KnowledgeGraphBuilder()
    return _builder


def build_graph_from_chunks(chunks: Sequence[Chunk]) -> GraphBuildResult:
    """Convenience function to build graph from chunks."""
    builder = get_graph_builder()
    return builder.build_from_chunks(chunks)


__all__ = [
    "KnowledgeGraphBuilder",
    "get_graph_builder",
    "build_graph_from_chunks",
]
