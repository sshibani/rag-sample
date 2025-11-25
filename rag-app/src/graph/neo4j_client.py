"""Neo4j client with connection pooling and retry logic."""

from __future__ import annotations

import threading
from contextlib import contextmanager
from typing import Any, Dict, Generator, List, Optional

from neo4j import GraphDatabase, Driver, Session, Result
from neo4j.exceptions import ServiceUnavailable, SessionExpired, TransientError

from config.settings import get_settings
from graph.errors import GraphConnectionError, GraphQueryError
from utils.logging import get_logger

LOGGER = get_logger("neo4j_client")

_driver: Optional[Driver] = None
_driver_lock = threading.Lock()


def get_driver() -> Driver:
    """Get or create Neo4j driver singleton (thread-safe)."""
    global _driver
    if _driver is None:
        with _driver_lock:
            # Double-check after acquiring lock
            if _driver is None:
                settings = get_settings()
                if not settings.neo4j_enabled:
                    raise GraphConnectionError("Neo4j is disabled (NEO4J_ENABLED=false)")

                try:
                    _driver = GraphDatabase.driver(
                        settings.neo4j_uri,
                        auth=(settings.neo4j_user, settings.neo4j_password or ""),
                        max_connection_pool_size=settings.neo4j_max_connection_pool_size,
                        connection_acquisition_timeout=settings.neo4j_connection_timeout,
                        max_transaction_retry_time=30.0,  # Prevent indefinite blocking
                    )
                    _driver.verify_connectivity()
                    LOGGER.info("Connected to Neo4j at %s", settings.neo4j_uri)
                except Exception as exc:
                    LOGGER.error("Failed to connect to Neo4j: %s", exc)
                    raise GraphConnectionError(f"Failed to connect to Neo4j: {exc}") from exc

    return _driver


def close_driver() -> None:
    """Close the Neo4j driver (thread-safe)."""
    global _driver
    with _driver_lock:
        if _driver is not None:
            _driver.close()
            _driver = None
            LOGGER.info("Neo4j driver closed")


@contextmanager
def get_session() -> Generator[Session, None, None]:
    """Get a Neo4j session with automatic cleanup."""
    settings = get_settings()
    driver = get_driver()
    session = driver.session(database=settings.neo4j_database)
    try:
        yield session
    finally:
        session.close()


def execute_query(
    query: str,
    parameters: Optional[Dict[str, Any]] = None,
    *,
    max_retries: int = 3,
) -> List[Dict[str, Any]]:
    """
    Execute a Cypher query with retry logic.

    Args:
        query: Cypher query string
        parameters: Query parameters
        max_retries: Maximum retry attempts for transient errors

    Returns:
        List of result records as dictionaries
    """
    parameters = parameters or {}
    last_error: Optional[Exception] = None

    for attempt in range(max_retries):
        try:
            with get_session() as session:
                result: Result = session.run(query, parameters)
                return [dict(record) for record in result]
        except (ServiceUnavailable, SessionExpired, TransientError) as exc:
            last_error = exc
            LOGGER.warning(
                "Neo4j transient error (attempt %d/%d): %s",
                attempt + 1,
                max_retries,
                exc,
            )
            if attempt < max_retries - 1:
                continue
        except Exception as exc:
            LOGGER.error("Neo4j query failed: %s", exc)
            raise GraphQueryError(f"Query failed: {exc}") from exc

    raise GraphQueryError(f"Query failed after {max_retries} retries: {last_error}")


def execute_write(
    query: str,
    parameters: Optional[Dict[str, Any]] = None,
    *,
    max_retries: int = 3,
) -> Dict[str, Any]:
    """
    Execute a write transaction with retry logic.

    Args:
        query: Cypher query string
        parameters: Query parameters
        max_retries: Maximum retry attempts for transient errors

    Returns:
        Query counters (nodes_created, relationships_created, etc.)
    """
    parameters = parameters or {}
    last_error: Optional[Exception] = None

    for attempt in range(max_retries):
        try:
            with get_session() as session:

                def _write_tx(tx):
                    result = tx.run(query, parameters)
                    summary = result.consume()
                    return {
                        "nodes_created": summary.counters.nodes_created,
                        "nodes_deleted": summary.counters.nodes_deleted,
                        "relationships_created": summary.counters.relationships_created,
                        "relationships_deleted": summary.counters.relationships_deleted,
                        "properties_set": summary.counters.properties_set,
                    }

                return session.execute_write(_write_tx)
        except (ServiceUnavailable, SessionExpired, TransientError) as exc:
            last_error = exc
            LOGGER.warning(
                "Neo4j transient error (attempt %d/%d): %s",
                attempt + 1,
                max_retries,
                exc,
            )
            if attempt < max_retries - 1:
                continue
        except Exception as exc:
            LOGGER.error("Neo4j write failed: %s", exc)
            raise GraphQueryError(f"Write failed: {exc}") from exc

    raise GraphQueryError(f"Write failed after {max_retries} retries: {last_error}")


def health_check() -> Dict[str, Any]:
    """Check Neo4j connectivity and return status."""
    settings = get_settings()
    if not settings.neo4j_enabled:
        return {"status": "disabled", "enabled": False}

    try:
        result = execute_query(
            """
            CALL dbms.components() YIELD name, versions
            RETURN name, versions[0] as version
            """
        )
        version = result[0]["version"] if result else "unknown"

        counts = execute_query(
            """
            OPTIONAL MATCH (d:Document)
            WITH count(d) as docs
            OPTIONAL MATCH (c:Chunk)
            WITH docs, count(c) as chunks
            OPTIONAL MATCH (e:Entity)
            RETURN docs, chunks, count(e) as entities
            """
        )
        count_data = counts[0] if counts else {"docs": 0, "chunks": 0, "entities": 0}

        return {
            "status": "healthy",
            "enabled": True,
            "version": version,
            "uri": settings.neo4j_uri,
            "database": settings.neo4j_database,
            "node_counts": {
                "documents": count_data.get("docs", 0),
                "chunks": count_data.get("chunks", 0),
                "entities": count_data.get("entities", 0),
            },
        }
    except GraphConnectionError:
        return {"status": "disconnected", "enabled": True, "error": "Connection failed"}
    except Exception as exc:
        return {"status": "error", "enabled": True, "error": str(exc)}


__all__ = [
    "get_driver",
    "close_driver",
    "get_session",
    "execute_query",
    "execute_write",
    "health_check",
]
