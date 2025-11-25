"""Type definitions for knowledge graph."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class ExtractedEntity:
    """Entity extracted from text."""

    name: str
    type: str
    normalized_name: str
    start_char: int = 0
    end_char: int = 0


@dataclass
class ChunkEntities:
    """Entities extracted from a single chunk."""

    chunk_uuid: str
    doc_id: str
    chunk_id: int
    text_preview: str
    entities: List[ExtractedEntity] = field(default_factory=list)


@dataclass
class DocumentNode:
    """Document node for Neo4j."""

    doc_id: str
    file_name: str
    file_hash: Optional[str] = None
    source: Optional[str] = None
    ingest_time: Optional[str] = None


@dataclass
class ChunkNode:
    """Chunk node for Neo4j."""

    chunk_uuid: str
    doc_id: str
    chunk_id: int
    text_preview: str
    chunk_hash: Optional[str] = None


@dataclass
class EntityNode:
    """Entity node for Neo4j."""

    name: str
    type: str
    normalized_name: str


@dataclass
class GraphBuildResult:
    """Result of graph building operation."""

    documents_created: int = 0
    chunks_created: int = 0
    entities_created: int = 0
    entities_merged: int = 0
    mentions_created: int = 0
    errors: List[str] = field(default_factory=list)


__all__ = [
    "ExtractedEntity",
    "ChunkEntities",
    "DocumentNode",
    "ChunkNode",
    "EntityNode",
    "GraphBuildResult",
]
