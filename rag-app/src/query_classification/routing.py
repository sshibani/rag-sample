"""Routing strategies for different query types."""

from __future__ import annotations

from typing import Dict

from query_classification.types import QueryType, RoutingStrategy


# Default routing strategies per query type
DEFAULT_STRATEGIES: Dict[QueryType, RoutingStrategy] = {
    QueryType.FACTUAL: RoutingStrategy(
        top_k=3,
        ann_k=32,
        rerank_enabled=True,
        diversity_per_doc=2,
        entity_boost=1.5,
    ),
    QueryType.ANALYTICAL: RoutingStrategy(
        top_k=5,
        ann_k=32,
        rerank_enabled=True,
        diversity_per_doc=3,
        entity_boost=1.2,
    ),
    QueryType.PROCEDURAL: RoutingStrategy(
        top_k=4,
        ann_k=32,
        rerank_enabled=True,
        diversity_per_doc=1,
        entity_boost=1.0,
    ),
    QueryType.COMPARATIVE: RoutingStrategy(
        top_k=6,
        ann_k=32,
        rerank_enabled=True,
        diversity_per_doc=3,
        entity_boost=1.3,
    ),
    QueryType.EXPLORATORY: RoutingStrategy(
        top_k=7,
        ann_k=32,
        rerank_enabled=True,
        diversity_per_doc=2,
        entity_boost=1.0,
    ),
}


def get_routing_strategy(query_type: QueryType) -> RoutingStrategy:
    """
    Get routing strategy for a given query type.

    Args:
        query_type: Classified query type

    Returns:
        RoutingStrategy with optimized parameters
    """
    return DEFAULT_STRATEGIES.get(query_type, DEFAULT_STRATEGIES[QueryType.EXPLORATORY])
