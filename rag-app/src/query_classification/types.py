"""Type definitions for query classification and routing."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional


class QueryType(str, Enum):
    """Types of queries that can be classified."""

    FACTUAL = "factual"
    ANALYTICAL = "analytical"
    PROCEDURAL = "procedural"
    COMPARATIVE = "comparative"
    EXPLORATORY = "exploratory"


@dataclass
class ClassificationResult:
    """Result of query classification."""

    query_type: QueryType
    confidence: float
    entities: List[str] = field(default_factory=list)
    features: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RoutingStrategy:
    """Retrieval strategy parameters for a given query type."""

    top_k: int
    ann_k: int
    rerank_enabled: bool
    diversity_per_doc: int
    filters: Optional[Dict[str, Any]] = None
    entity_boost: float = 1.0

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "top_k": self.top_k,
            "ann_k": self.ann_k,
            "rerank_enabled": self.rerank_enabled,
            "diversity_per_doc": self.diversity_per_doc,
            "filters": self.filters,
            "entity_boost": self.entity_boost,
        }
