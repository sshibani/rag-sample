"""Neo4j schema management - constraints and indexes."""

from __future__ import annotations

from graph.errors import GraphSchemaError
from graph.neo4j_client import execute_write, execute_query
from utils.logging import get_logger

LOGGER = get_logger("graph_schema")

CONSTRAINTS = [
    """
    CREATE CONSTRAINT doc_id_unique IF NOT EXISTS
    FOR (d:Document) REQUIRE d.doc_id IS UNIQUE
    """,
    """
    CREATE CONSTRAINT chunk_uuid_unique IF NOT EXISTS
    FOR (c:Chunk) REQUIRE c.chunk_uuid IS UNIQUE
    """,
    """
    CREATE CONSTRAINT entity_norm_type_unique IF NOT EXISTS
    FOR (e:Entity) REQUIRE (e.normalized_name, e.type) IS UNIQUE
    """,
]

INDEXES = [
    "CREATE INDEX doc_file_name IF NOT EXISTS FOR (d:Document) ON (d.file_name)",
    "CREATE INDEX doc_source IF NOT EXISTS FOR (d:Document) ON (d.source)",
    "CREATE INDEX chunk_doc_id IF NOT EXISTS FOR (c:Chunk) ON (c.doc_id)",
    "CREATE INDEX chunk_id IF NOT EXISTS FOR (c:Chunk) ON (c.chunk_id)",
    "CREATE INDEX entity_name IF NOT EXISTS FOR (e:Entity) ON (e.name)",
    "CREATE INDEX entity_type IF NOT EXISTS FOR (e:Entity) ON (e.type)",
    "CREATE INDEX entity_normalized IF NOT EXISTS FOR (e:Entity) ON (e.normalized_name)",
]


def ensure_schema() -> dict:
    """
    Ensure all schema constraints and indexes exist.

    Returns:
        Dict with counts of created constraints/indexes
    """
    results = {
        "constraints_created": 0,
        "indexes_created": 0,
        "errors": [],
    }

    for constraint in CONSTRAINTS:
        try:
            execute_write(constraint.strip())
            results["constraints_created"] += 1
            LOGGER.debug("Created constraint: %s", constraint[:50])
        except Exception as exc:
            if "already exists" not in str(exc).lower():
                results["errors"].append(f"Constraint error: {exc}")
                LOGGER.warning("Constraint creation issue: %s", exc)

    for index in INDEXES:
        try:
            execute_write(index.strip())
            results["indexes_created"] += 1
            LOGGER.debug("Created index: %s", index[:50])
        except Exception as exc:
            if "already exists" not in str(exc).lower():
                results["errors"].append(f"Index error: {exc}")
                LOGGER.warning("Index creation issue: %s", exc)

    if results["errors"]:
        LOGGER.warning("Schema issues: %s", results["errors"])

    LOGGER.info(
        "Schema ensured: %d constraints, %d indexes",
        results["constraints_created"],
        results["indexes_created"],
    )
    return results


def drop_all_data() -> dict:
    """
    Drop all nodes and relationships (for testing/reset).

    Returns:
        Dict with deletion counts
    """
    LOGGER.warning("Dropping all graph data!")

    total_deleted = 0
    batch_size = 10000

    while True:
        result = execute_write(
            f"""
            MATCH (n)
            WITH n LIMIT {batch_size}
            DETACH DELETE n
            RETURN count(*) as deleted
            """
        )
        deleted = result.get("nodes_deleted", 0)
        total_deleted += deleted
        if deleted < batch_size:
            break

    LOGGER.info("Deleted %d nodes", total_deleted)
    return {"nodes_deleted": total_deleted}


def get_schema_info() -> dict:
    """Get current schema information."""
    constraints = execute_query("SHOW CONSTRAINTS")
    indexes = execute_query("SHOW INDEXES")

    return {
        "constraints": [c.get("name") for c in constraints],
        "indexes": [i.get("name") for i in indexes],
    }


__all__ = ["ensure_schema", "drop_all_data", "get_schema_info", "CONSTRAINTS", "INDEXES"]
