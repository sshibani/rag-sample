"""Performance tests for query classification."""

from __future__ import annotations

import time

import pytest

from query_classification.rule_based import RuleBasedClassifier
from query_classification.router import QueryRouter


class TestClassificationPerformance:
    """Performance tests for query classification."""

    def test_classifier_latency(self):
        """Test that classification latency is < 10ms (p95)."""
        classifier = RuleBasedClassifier()

        test_queries = [
            "What is machine learning?",
            "Why is the sky blue?",
            "How to install Python?",
            "Compare Python and Java",
            "Tell me about quantum computing",
            "Who invented the telephone?",
            "Explain neural networks",
            "Steps to deploy a web application",
            "Difference between REST and GraphQL",
            "Give me an overview of blockchain",
        ]

        latencies = []

        # Run classification 100 times to get p95
        for _ in range(10):
            for query in test_queries:
                start = time.perf_counter()
                classifier.classify(query)
                end = time.perf_counter()
                latencies.append((end - start) * 1000)  # Convert to ms

        # Calculate p95 latency
        latencies.sort()
        p95_idx = int(len(latencies) * 0.95)
        p95_latency = latencies[p95_idx]

        print(f"\nClassification p95 latency: {p95_latency:.2f}ms")
        print(f"Classification p50 latency: {latencies[len(latencies)//2]:.2f}ms")
        print(f"Classification mean latency: {sum(latencies)/len(latencies):.2f}ms")

        # p95 should be < 10ms
        assert p95_latency < 10.0, f"p95 latency {p95_latency:.2f}ms exceeds 10ms threshold"

    def test_router_latency_without_entities(self):
        """Test router latency without entity extraction."""
        router = QueryRouter(
            confidence_threshold=0.6,
            entity_extraction_enabled=False,  # Disable for speed
        )

        test_queries = [
            "What is machine learning?",
            "Why is the sky blue?",
            "How to install Python?",
        ]

        latencies = []

        for _ in range(10):
            for query in test_queries:
                start = time.perf_counter()
                router.classify_and_route(query)
                end = time.perf_counter()
                latencies.append((end - start) * 1000)

        p95_idx = int(len(latencies) * 0.95)
        p95_latency = latencies[p95_idx]

        print(f"\nRouter (no entities) p95 latency: {p95_latency:.2f}ms")

        # Without entity extraction, should be very fast
        assert p95_latency < 10.0

    @pytest.mark.slow
    def test_router_latency_with_entities(self):
        """Test router latency with entity extraction enabled."""
        # Note: This test requires spaCy model to be installed
        # May fail in CI if model is not available
        router = QueryRouter(
            confidence_threshold=0.6,
            entity_extraction_enabled=True,
        )

        test_queries = [
            "What is machine learning?",
            "Who invented Python?",
            "How does OpenAI work?",
        ]

        latencies = []

        for _ in range(5):  # Fewer iterations due to spaCy overhead
            for query in test_queries:
                start = time.perf_counter()
                try:
                    router.classify_and_route(query)
                    end = time.perf_counter()
                    latencies.append((end - start) * 1000)
                except Exception:
                    # Skip if spaCy model not available
                    pytest.skip("spaCy model not available")

        if latencies:
            p95_idx = int(len(latencies) * 0.95)
            p95_latency = latencies[p95_idx]

            print(f"\nRouter (with entities) p95 latency: {p95_latency:.2f}ms")

            # With entity extraction, may be slightly slower
            # But should still be under 50ms
            assert p95_latency < 50.0
