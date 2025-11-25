"""Graph-specific exceptions."""

from __future__ import annotations


class GraphError(Exception):
    """Base exception for graph operations."""

    pass


class GraphConnectionError(GraphError):
    """Failed to connect to Neo4j."""

    pass


class GraphSchemaError(GraphError):
    """Schema constraint or index error."""

    pass


class GraphQueryError(GraphError):
    """Query execution failed."""

    pass


class EntityExtractionError(GraphError):
    """Entity extraction failed."""

    pass


__all__ = [
    "GraphError",
    "GraphConnectionError",
    "GraphSchemaError",
    "GraphQueryError",
    "EntityExtractionError",
]
