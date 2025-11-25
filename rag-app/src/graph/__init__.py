"""Knowledge graph module for Neo4j integration."""

from graph.errors import (
    GraphError,
    GraphConnectionError,
    GraphSchemaError,
    GraphQueryError,
    EntityExtractionError,
)
from graph.types import (
    ExtractedEntity,
    ChunkEntities,
    DocumentNode,
    ChunkNode,
    EntityNode,
    GraphBuildResult,
)
from graph.neo4j_client import (
    get_driver,
    close_driver,
    get_session,
    execute_query,
    execute_write,
    health_check,
)
from graph.schema import ensure_schema, drop_all_data, get_schema_info
from graph.entity_extractor import GraphEntityExtractor, get_entity_extractor
from graph.graph_builder import (
    KnowledgeGraphBuilder,
    get_graph_builder,
    build_graph_from_chunks,
)

__all__ = [
    # Errors
    "GraphError",
    "GraphConnectionError",
    "GraphSchemaError",
    "GraphQueryError",
    "EntityExtractionError",
    # Types
    "ExtractedEntity",
    "ChunkEntities",
    "DocumentNode",
    "ChunkNode",
    "EntityNode",
    "GraphBuildResult",
    # Client
    "get_driver",
    "close_driver",
    "get_session",
    "execute_query",
    "execute_write",
    "health_check",
    # Schema
    "ensure_schema",
    "drop_all_data",
    "get_schema_info",
    # Entity extraction
    "GraphEntityExtractor",
    "get_entity_extractor",
    # Graph builder
    "KnowledgeGraphBuilder",
    "get_graph_builder",
    "build_graph_from_chunks",
]
