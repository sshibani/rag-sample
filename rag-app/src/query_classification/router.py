"""Query router for classification and strategy selection."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from query_classification.entity_extraction import EntityExtractor
from query_classification.routing import get_routing_strategy
from query_classification.rule_based import RuleBasedClassifier
from query_classification.types import ClassificationResult, QueryType, RoutingStrategy
from utils.logging import get_logger

LOGGER = get_logger("query_router")


class QueryRouter:
    """
    Routes queries to optimized retrieval strategies based on classification.

    Combines classification, entity extraction, and routing logic.
    """

    def __init__(
        self,
        confidence_threshold: float = 0.6,
        entity_extraction_enabled: bool = True,
        entity_expansion_dict_path: Optional[str] = None,
    ):
        """
        Initialize query router.

        Args:
            confidence_threshold: Minimum confidence to use classified strategy (fallback if below)
            entity_extraction_enabled: Whether to extract entities
            entity_expansion_dict_path: Path to entity expansion dictionary
        """
        self.confidence_threshold = confidence_threshold
        self.entity_extraction_enabled = entity_extraction_enabled
        self._classifier = RuleBasedClassifier()
        self._entity_extractor = EntityExtractor(expansion_dict_path=entity_expansion_dict_path)

    def classify_and_route(self, query: str) -> tuple[ClassificationResult, RoutingStrategy]:
        """
        Classify query and determine routing strategy.

        Args:
            query: User query text

        Returns:
            (ClassificationResult, RoutingStrategy) tuple
        """
        # Classify query
        classification = self._classifier.classify(query)

        # Extract entities if enabled and create new classification result
        if self.entity_extraction_enabled:
            from query_classification.types import ClassificationResult

            entities = self._entity_extractor.extract_and_expand(query)
            classification = ClassificationResult(
                query_type=classification.query_type,
                confidence=classification.confidence,
                entities=entities,
                features=classification.features,
            )

        # Get routing strategy
        if classification.confidence >= self.confidence_threshold:
            strategy = get_routing_strategy(classification.query_type)
            LOGGER.info(
                "Query classified as %s (confidence=%.2f), using specialized strategy",
                classification.query_type.value,
                classification.confidence,
            )
        else:
            # Fallback to exploratory strategy
            strategy = get_routing_strategy(QueryType.EXPLORATORY)
            LOGGER.info(
                "Low confidence (%.2f < %.2f), using default exploratory strategy",
                classification.confidence,
                self.confidence_threshold,
            )

        return classification, strategy

    def apply_entity_boost(
        self,
        filters: Optional[Dict[str, Any]],
        entities: List[str],
        boost_factor: float = 1.5,
    ) -> Optional[Dict[str, Any]]:
        """
        Apply entity-based boosting to Qdrant filters.

        Note: This is a placeholder for future entity boosting logic.
        Qdrant's current filter system doesn't support score boosting directly,
        so this would require a post-processing step or custom scoring.

        Args:
            filters: Existing Qdrant filters
            entities: Extracted entities
            boost_factor: Boost multiplier for entity matches

        Returns:
            Updated filters (currently returns original filters)
        """
        # TODO: Implement entity boosting logic
        # Options:
        # 1. Use Qdrant's payload-based filtering to prioritize docs with entities
        # 2. Post-process results to boost scores for entity matches
        # 3. Use query expansion to include entity terms
        if entities:
            LOGGER.debug("Entities detected: %s (boost=%.2f)", entities, boost_factor)
        return filters
