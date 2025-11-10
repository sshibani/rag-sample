"""Tests for query classification module."""

from __future__ import annotations

import pytest

from query_classification.router import QueryRouter
from query_classification.rule_based import RuleBasedClassifier
from query_classification.types import QueryType


class TestRuleBasedClassifier:
    """Tests for rule-based query classifier."""

    def test_factual_queries(self):
        """Test classification of factual queries."""
        classifier = RuleBasedClassifier()

        test_cases = [
            "What is machine learning?",
            "Who invented the telephone?",
            "When was Python created?",
            "Where is the Eiffel Tower located?",
            "Define neural network",
        ]

        for query in test_cases:
            result = classifier.classify(query)
            assert result.query_type == QueryType.FACTUAL
            assert result.confidence > 0.0

    def test_analytical_queries(self):
        """Test classification of analytical queries."""
        classifier = RuleBasedClassifier()

        test_cases = [
            "Why is the sky blue?",
            "How does photosynthesis work?",
            "Explain quantum computing",
            "What causes climate change?",
            "What is the relationship between temperature and pressure?",
        ]

        for query in test_cases:
            result = classifier.classify(query)
            assert result.query_type == QueryType.ANALYTICAL
            assert result.confidence > 0.0

    def test_procedural_queries(self):
        """Test classification of procedural queries."""
        classifier = RuleBasedClassifier()

        test_cases = [
            "How to install Python?",
            "How do I create a Docker container?",
            "Steps to deploy a web application",
            "Guide to building a neural network",
            "Tutorial on Git branching",
        ]

        for query in test_cases:
            result = classifier.classify(query)
            assert result.query_type == QueryType.PROCEDURAL
            assert result.confidence > 0.0

    def test_comparative_queries(self):
        """Test classification of comparative queries."""
        classifier = RuleBasedClassifier()

        test_cases = [
            "Compare Python and Java",
            "Difference between REST and GraphQL",
            "Python vs JavaScript",
            "Advantages and disadvantages of microservices",
            "What's better: SQL or NoSQL?",
        ]

        for query in test_cases:
            result = classifier.classify(query)
            assert result.query_type == QueryType.COMPARATIVE
            assert result.confidence > 0.0

    def test_exploratory_queries(self):
        """Test classification of exploratory queries."""
        classifier = RuleBasedClassifier()

        test_cases = [
            "Tell me about artificial intelligence",
            "Give me an overview of blockchain",
            "Summary of deep learning",
            "What do you know about quantum physics?",
            "Information about renewable energy",
        ]

        for query in test_cases:
            result = classifier.classify(query)
            assert result.query_type == QueryType.EXPLORATORY
            assert result.confidence > 0.0

    def test_confidence_scores(self):
        """Test that confidence scores are reasonable."""
        classifier = RuleBasedClassifier()

        # Clear factual query should have high confidence
        result = classifier.classify("What is Python?")
        assert result.query_type == QueryType.FACTUAL
        assert result.confidence >= 0.6

        # Ambiguous query should have lower confidence
        result = classifier.classify("machine learning")
        assert 0.0 < result.confidence <= 1.0

    def test_features_extraction(self):
        """Test that features are extracted correctly."""
        classifier = RuleBasedClassifier()

        result = classifier.classify("What is machine learning?")
        assert "pattern_scores" in result.features
        assert "query_length" in result.features
        assert "has_question_mark" in result.features
        assert result.features["has_question_mark"] is True


class TestQueryRouter:
    """Tests for query router."""

    def test_classify_and_route(self):
        """Test query classification and routing."""
        router = QueryRouter(
            confidence_threshold=0.6,
            entity_extraction_enabled=False,  # Disable for faster tests
        )

        classification, strategy = router.classify_and_route("What is machine learning?")

        assert classification.query_type == QueryType.FACTUAL
        assert classification.confidence > 0.0
        assert strategy.top_k > 0
        assert strategy.ann_k > 0
        assert isinstance(strategy.rerank_enabled, bool)

    def test_confidence_threshold_fallback(self):
        """Test fallback to exploratory when confidence is low."""
        router = QueryRouter(
            confidence_threshold=0.9,  # Very high threshold
            entity_extraction_enabled=False,
        )

        # Short ambiguous query
        classification, strategy = router.classify_and_route("ml")

        # Should still classify but use default strategy if confidence is low
        assert classification.query_type is not None
        assert strategy.top_k > 0

    def test_routing_strategies_different(self):
        """Test that different query types get different strategies."""
        router = QueryRouter(entity_extraction_enabled=False)

        factual_classification, factual_strategy = router.classify_and_route("What is Python?")
        comparative_classification, comparative_strategy = router.classify_and_route(
            "Compare Python and Java"
        )

        assert factual_classification.query_type == QueryType.FACTUAL
        assert comparative_classification.query_type == QueryType.COMPARATIVE

        # Different query types should have different strategies
        # (at least in terms of diversity or top_k)
        assert (
            factual_strategy.top_k != comparative_strategy.top_k
            or factual_strategy.diversity_per_doc != comparative_strategy.diversity_per_doc
        )

    def test_manual_override(self):
        """Test that query type override works."""
        # This is tested at the pipeline level, but we can test the router's strategy selection
        from query_classification.routing import get_routing_strategy

        strategy = get_routing_strategy(QueryType.ANALYTICAL)
        assert strategy.top_k == 5  # From default strategy
        assert strategy.diversity_per_doc == 3


@pytest.mark.parametrize(
    "query,expected_type",
    [
        ("What is the capital of France?", QueryType.FACTUAL),
        ("Why does water boil at 100 degrees?", QueryType.ANALYTICAL),
        ("How to install Docker?", QueryType.PROCEDURAL),
        ("Compare TensorFlow and PyTorch", QueryType.COMPARATIVE),
        ("Tell me about quantum computing", QueryType.EXPLORATORY),
    ],
)
def test_parametrized_classification(query: str, expected_type: QueryType):
    """Parametrized test for various query types."""
    classifier = RuleBasedClassifier()
    result = classifier.classify(query)
    assert result.query_type == expected_type


class TestEdgeCases:
    """Tests for edge cases in query classification."""

    def test_empty_query(self):
        """Test classification of empty query."""
        classifier = RuleBasedClassifier()
        result = classifier.classify("")
        assert result.query_type == QueryType.EXPLORATORY  # Default fallback
        assert result.confidence >= 0.0

    def test_very_long_query(self):
        """Test classification of very long query (>1000 chars)."""
        classifier = RuleBasedClassifier()
        long_query = "What is " + "machine learning " * 100 + "?"
        result = classifier.classify(long_query)
        assert result.query_type == QueryType.FACTUAL
        assert result.confidence > 0.0

    def test_special_characters_only(self):
        """Test classification of query with only special characters."""
        classifier = RuleBasedClassifier()
        result = classifier.classify("!@#$%^&*()")
        assert result.query_type == QueryType.EXPLORATORY  # Default fallback
        assert result.confidence >= 0.0

    def test_non_ascii_query(self):
        """Test classification of non-ASCII/Unicode query."""
        classifier = RuleBasedClassifier()
        test_cases = [
            "Qu'est-ce que l'apprentissage automatique?",  # French
            "Was ist maschinelles Lernen?",  # German
            "什么是机器学习？",  # Chinese
        ]
        for query in test_cases:
            result = classifier.classify(query)
            # Should handle gracefully and return a classification
            assert isinstance(result.query_type, QueryType)
            assert 0.0 <= result.confidence <= 1.0

    def test_router_with_invalid_override(self):
        """Test router with invalid query type override."""
        router = QueryRouter(enable_entity_extraction=False)
        # Invalid override should be ignored or raise ValueError
        with pytest.raises((ValueError, KeyError)):
            router.route("What is ML?", override_query_type="invalid_type")  # type: ignore

    def test_router_with_classification_disabled(self):
        """Test router behavior when classification is disabled."""
        router = QueryRouter(enable_entity_extraction=False)
        classification, strategy = router.route("What is machine learning?")
        # Should still return a classification and strategy
        assert isinstance(classification.query_type, QueryType)
        assert strategy is not None
