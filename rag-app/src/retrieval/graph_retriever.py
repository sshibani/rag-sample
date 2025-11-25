"""Graph-based retrieval using Neo4j knowledge graph."""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Set

from config.settings import get_settings
from graph.entity_extractor import GraphEntityExtractor
from graph.errors import GraphConnectionError, GraphQueryError
from graph.neo4j_client import execute_query
from utils.logging import get_logger

LOGGER = get_logger("graph_retriever")


class RetrievedChunk:
    """Chunk retrieved from graph traversal."""

    def __init__(
        self,
        id: str,
        text: str,
        score: float,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        self.id = id
        self.text = text
        self.score = score
        self.metadata = metadata or {}

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for fusion compatibility."""
        return {
            "id": self.id,
            "text": self.text,
            "score": self.score,
            "metadata": self.metadata,
        }


class GraphRetriever:
    """
    Retrieve chunks via knowledge graph traversal.

    Flow:
    1. Extract entities from query using spaCy
    2. Find matching entities in Neo4j
    3. Traverse to find chunks mentioning those entities
    4. Score by mention count and graph distance
    5. Return chunks with graph metadata
    """

    def __init__(
        self,
        max_depth: int = 1,
        max_entities: int = 10,
        entity_types: Optional[Set[str]] = None,
    ):
        settings = get_settings()
        self.max_depth = max_depth or settings.graph_traversal_depth
        self.max_entities = max_entities or settings.graph_max_entities

        if entity_types is None:
            type_str = settings.graph_entity_types
            entity_types = {t.strip().upper() for t in type_str.split(",")}

        self.entity_types = entity_types
        self._extractor = GraphEntityExtractor(entity_types=entity_types)

        LOGGER.info(
            "GraphRetriever initialized: max_depth=%d, max_entities=%d, types=%s",
            self.max_depth,
            self.max_entities,
            self.entity_types,
        )

    def extract_query_entities(self, query: str) -> List[str]:
        """Extract entity names from query text."""
        entities = self._extractor.extract_from_text(query)
        normalized_names = [e.normalized_name for e in entities]

        if len(normalized_names) > self.max_entities:
            normalized_names = normalized_names[: self.max_entities]
            LOGGER.debug(
                "Truncated query entities to %d (from %d)",
                self.max_entities,
                len(entities),
            )

        LOGGER.debug("Extracted %d entities from query: %s", len(normalized_names), normalized_names)
        return normalized_names

    def retrieve_by_entities(
        self,
        entity_names: List[str],
        limit: int = 20,
        depth: Optional[int] = None,
    ) -> List[RetrievedChunk]:
        """
        Retrieve chunks connected to given entities via graph traversal.

        Args:
            entity_names: Normalized entity names to search for
            limit: Maximum chunks to return
            depth: Traversal depth (1 = direct mentions, 2 = co-mentioned entities)

        Returns:
            List of RetrievedChunk with graph scores
        """
        if not entity_names:
            return []

        depth = depth or self.max_depth
        settings = get_settings()

        if not settings.neo4j_enabled:
            LOGGER.debug("Neo4j disabled, skipping graph retrieval")
            return []

        try:
            if depth == 1:
                return self._retrieve_direct_mentions(entity_names, limit)
            else:
                return self._retrieve_with_expansion(entity_names, limit, depth)
        except GraphConnectionError as exc:
            LOGGER.warning("Graph connection failed: %s", exc)
            return []
        except GraphQueryError as exc:
            LOGGER.warning("Graph query failed: %s", exc)
            return []

    def _retrieve_direct_mentions(
        self,
        entity_names: List[str],
        limit: int,
    ) -> List[RetrievedChunk]:
        """Retrieve chunks that directly mention the given entities."""
        query = """
        UNWIND $entity_names as entity_name
        MATCH (e:Entity)
        WHERE e.normalized_name = entity_name
        MATCH (c:Chunk)-[m:MENTIONS]->(e)
        WITH c, collect(DISTINCT e.name) as matched_entities,
             sum(m.count) as total_mentions,
             count(DISTINCT e) as entity_count
        RETURN c.chunk_uuid as id,
               c.text_preview as text,
               c.doc_id as doc_id,
               c.chunk_id as chunk_id,
               matched_entities,
               total_mentions,
               entity_count,
               1.0 * entity_count / $total_query_entities as entity_coverage,
               1.0 / (1.0 + log(1.0 + total_mentions)) as mention_score
        ORDER BY entity_count DESC, total_mentions DESC
        LIMIT $limit
        """

        results = execute_query(
            query,
            {
                "entity_names": entity_names,
                "total_query_entities": len(entity_names),
                "limit": limit,
            },
        )

        chunks = []
        for record in results:
            entity_coverage = record.get("entity_coverage", 0)
            mention_score = record.get("mention_score", 0)
            combined_score = 0.6 * entity_coverage + 0.4 * mention_score

            chunk = RetrievedChunk(
                id=record["id"],
                text=record.get("text", ""),
                score=combined_score,
                metadata={
                    "doc_id": record.get("doc_id"),
                    "chunk_id": record.get("chunk_id"),
                    "graph_entities": record.get("matched_entities", []),
                    "graph_mentions": record.get("total_mentions", 0),
                    "graph_depth": 1,
                    "retrieval_source": "graph",
                },
            )
            chunks.append(chunk)

        LOGGER.info(
            "Graph retrieval found %d chunks for %d entities",
            len(chunks),
            len(entity_names),
        )
        return chunks

    def _retrieve_with_expansion(
        self,
        entity_names: List[str],
        limit: int,
        depth: int,
    ) -> List[RetrievedChunk]:
        """
        Retrieve chunks with entity expansion (multi-hop).

        At depth=2: Also find chunks mentioning entities co-mentioned with query entities.
        """
        query = """
        // Find direct matches first
        UNWIND $entity_names as entity_name
        MATCH (e:Entity)
        WHERE e.normalized_name = entity_name

        // Get chunks directly mentioning query entities (depth 1)
        OPTIONAL MATCH (c1:Chunk)-[m1:MENTIONS]->(e)

        // Get co-mentioned entities (entities in same chunks as query entities)
        OPTIONAL MATCH (c1)-[:MENTIONS]->(related:Entity)
        WHERE related <> e AND $depth >= 2

        // Get chunks mentioning related entities (depth 2)
        OPTIONAL MATCH (c2:Chunk)-[m2:MENTIONS]->(related)
        WHERE c2 <> c1 AND $depth >= 2

        WITH collect(DISTINCT {
            chunk: c1,
            entities: collect(DISTINCT e.name),
            depth: 1,
            mentions: sum(m1.count)
        }) as direct_chunks,
        collect(DISTINCT {
            chunk: c2,
            entities: collect(DISTINCT related.name),
            depth: 2,
            mentions: sum(m2.count)
        }) as expanded_chunks

        // Combine and deduplicate
        UNWIND (direct_chunks + expanded_chunks) as item
        WHERE item.chunk IS NOT NULL
        WITH item.chunk as c,
             item.entities as entities,
             min(item.depth) as depth,
             sum(item.mentions) as mentions

        RETURN c.chunk_uuid as id,
               c.text_preview as text,
               c.doc_id as doc_id,
               c.chunk_id as chunk_id,
               entities as matched_entities,
               mentions as total_mentions,
               depth as graph_depth
        ORDER BY depth ASC, mentions DESC
        LIMIT $limit
        """

        try:
            results = execute_query(
                query,
                {
                    "entity_names": entity_names,
                    "depth": depth,
                    "limit": limit,
                },
            )
        except GraphQueryError:
            LOGGER.warning("Multi-hop query failed, falling back to direct mentions")
            return self._retrieve_direct_mentions(entity_names, limit)

        chunks = []
        for record in results:
            graph_depth = record.get("graph_depth", 1)
            mentions = record.get("total_mentions", 0) or 0

            depth_penalty = 1.0 / graph_depth
            mention_score = 1.0 / (1.0 + (mentions if mentions > 0 else 0) ** 0.5)
            combined_score = 0.7 * depth_penalty + 0.3 * mention_score

            chunk = RetrievedChunk(
                id=record["id"],
                text=record.get("text", ""),
                score=combined_score,
                metadata={
                    "doc_id": record.get("doc_id"),
                    "chunk_id": record.get("chunk_id"),
                    "graph_entities": record.get("matched_entities", []),
                    "graph_mentions": mentions,
                    "graph_depth": graph_depth,
                    "retrieval_source": "graph",
                },
            )
            chunks.append(chunk)

        LOGGER.info(
            "Graph retrieval (depth=%d) found %d chunks for %d entities",
            depth,
            len(chunks),
            len(entity_names),
        )
        return chunks

    def retrieve(
        self,
        query: str,
        limit: Optional[int] = None,
    ) -> List[RetrievedChunk]:
        """
        Main retrieval method: extract entities and find connected chunks.

        Args:
            query: Natural language query
            limit: Maximum chunks to return

        Returns:
            List of RetrievedChunk with graph scores and metadata
        """
        settings = get_settings()

        if not settings.neo4j_enabled or not settings.graph_retrieval_enabled:
            LOGGER.debug("Graph retrieval disabled")
            return []

        limit = limit or settings.graph_retrieval_top_k

        entity_names = self.extract_query_entities(query)
        if not entity_names:
            LOGGER.debug("No entities found in query: %s", query)
            return []

        return self.retrieve_by_entities(entity_names, limit=limit)


def get_graph_retriever() -> GraphRetriever:
    """Factory function to create GraphRetriever with settings."""
    settings = get_settings()
    return GraphRetriever(
        max_depth=settings.graph_traversal_depth,
        max_entities=settings.graph_max_entities,
    )


__all__ = [
    "GraphRetriever",
    "RetrievedChunk",
    "get_graph_retriever",
]
