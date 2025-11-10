"""Tests for filters and recency support."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from pipeline.query_pipeline import _build_filters_with_recency


class TestBuildFiltersWithRecency:
    """Test filter building with recency constraints."""

    def test_no_filters_no_recency(self):
        """Test that None is returned when no filters or recency provided."""
        result = _build_filters_with_recency(None, None)
        assert result is None

    def test_base_filters_only(self):
        """Test that base filters are returned unchanged when no recency."""
        base = {"must": [{"key": "docType", "match": {"value": "pdf"}}]}
        result = _build_filters_with_recency(base, None)
        assert result == base

    def test_recency_only(self):
        """Test that recency filter is created correctly."""
        result = _build_filters_with_recency(None, 7)

        assert result is not None
        assert "must" in result
        assert len(result["must"]) == 1

        recency_filter = result["must"][0]
        assert recency_filter["key"] == "modified_at"
        assert "range" in recency_filter
        assert "gte" in recency_filter["range"]

        # Verify the timestamp is approximately 7 days ago
        cutoff_str = recency_filter["range"]["gte"]
        cutoff = datetime.fromisoformat(cutoff_str)
        expected_cutoff = datetime.now(timezone.utc) - timedelta(days=7)

        # Allow 1 second tolerance
        assert abs((cutoff - expected_cutoff).total_seconds()) < 1

    def test_recency_30_days(self):
        """Test recency filter for 30 days."""
        result = _build_filters_with_recency(None, 30)

        assert result is not None
        assert "must" in result
        recency_filter = result["must"][0]

        cutoff_str = recency_filter["range"]["gte"]
        cutoff = datetime.fromisoformat(cutoff_str)
        expected_cutoff = datetime.now(timezone.utc) - timedelta(days=30)

        assert abs((cutoff - expected_cutoff).total_seconds()) < 1

    def test_recency_90_days(self):
        """Test recency filter for 90 days."""
        result = _build_filters_with_recency(None, 90)

        assert result is not None
        recency_filter = result["must"][0]
        cutoff_str = recency_filter["range"]["gte"]
        cutoff = datetime.fromisoformat(cutoff_str)
        expected_cutoff = datetime.now(timezone.utc) - timedelta(days=90)

        assert abs((cutoff - expected_cutoff).total_seconds()) < 1

    def test_combine_base_filters_and_recency(self):
        """Test combining base filters with recency."""
        base = {"must": [{"key": "docType", "match": {"value": "markdown"}}]}
        result = _build_filters_with_recency(base, 7)

        assert result is not None
        assert "must" in result
        assert len(result["must"]) == 2

        # First filter should be docType
        assert result["must"][0]["key"] == "docType"
        # Second filter should be modified_at
        assert result["must"][1]["key"] == "modified_at"

    def test_combine_with_existing_must_list(self):
        """Test combining when base filters already have a 'must' list."""
        base = {
            "must": [
                {"key": "docType", "match": {"value": "pdf"}},
                {"key": "tags", "match": {"any": ["tutorial", "guide"]}},
            ]
        }
        result = _build_filters_with_recency(base, 14)

        assert result is not None
        assert len(result["must"]) == 3
        assert result["must"][0]["key"] == "docType"
        assert result["must"][1]["key"] == "tags"
        assert result["must"][2]["key"] == "modified_at"

    def test_combine_with_single_must_dict(self):
        """Test combining when base filters have a single 'must' dict."""
        base = {"must": {"key": "docType", "match": {"value": "html"}}}
        result = _build_filters_with_recency(base, 7)

        assert result is not None
        assert isinstance(result["must"], list)
        assert len(result["must"]) == 2
        # First should be the original filter
        assert result["must"][0]["key"] == "docType"
        # Second should be recency
        assert result["must"][1]["key"] == "modified_at"

    def test_preserve_other_filter_keys(self):
        """Test that non-'must' filter keys are preserved."""
        base = {
            "must": [{"key": "docType", "match": {"value": "pdf"}}],
            "should": [{"key": "tags", "match": {"any": ["python", "golang"]}}],
        }
        result = _build_filters_with_recency(base, 7)

        assert result is not None
        assert "must" in result
        assert "should" in result
        assert result["should"] == base["should"]

    def test_recency_timestamp_format(self):
        """Test that recency timestamp is in ISO 8601 format."""
        result = _build_filters_with_recency(None, 1)

        cutoff_str = result["must"][0]["range"]["gte"]
        # Should be parseable as ISO 8601
        cutoff = datetime.fromisoformat(cutoff_str)
        assert cutoff.tzinfo is not None  # Should have timezone


class TestFilterExamples:
    """Test real-world filter examples."""

    def test_filter_by_doc_type(self):
        """Test filtering by document type."""
        base = {"must": [{"key": "docType", "match": {"value": "markdown"}}]}
        result = _build_filters_with_recency(base, None)
        assert result == base

    def test_filter_by_tags(self):
        """Test filtering by tags."""
        base = {"must": [{"key": "tags", "match": {"any": ["python", "tutorial"]}}]}
        result = _build_filters_with_recency(base, None)
        assert result == base

    def test_filter_by_source(self):
        """Test filtering by source."""
        base = {"must": [{"key": "source", "match": {"value": "wikipedia"}}]}
        result = _build_filters_with_recency(base, None)
        assert result == base

    def test_complex_filter_with_recency(self):
        """Test complex filter combining multiple conditions with recency."""
        base = {
            "must": [
                {"key": "docType", "match": {"value": "pdf"}},
                {"key": "tags", "match": {"any": ["research", "paper"]}},
            ],
            "should": [{"key": "author", "match": {"value": "John Doe"}}],
        }
        result = _build_filters_with_recency(base, 30)

        assert result is not None
        assert len(result["must"]) == 3
        # Verify recency filter was added
        assert result["must"][2]["key"] == "modified_at"
        # Verify 'should' clause preserved
        assert result["should"] == base["should"]


class TestRecencyScenarios:
    """Test different recency scenarios."""

    def test_recent_documents_only(self):
        """Test retrieving only recent documents (last 7 days)."""
        result = _build_filters_with_recency(None, 7)
        cutoff_str = result["must"][0]["range"]["gte"]
        cutoff = datetime.fromisoformat(cutoff_str)

        # A document modified 5 days ago should be included
        recent_doc_time = datetime.now(timezone.utc) - timedelta(days=5)
        assert recent_doc_time > cutoff

        # A document modified 10 days ago should be excluded
        old_doc_time = datetime.now(timezone.utc) - timedelta(days=10)
        assert old_doc_time < cutoff

    def test_monthly_documents(self):
        """Test retrieving documents from last 30 days."""
        result = _build_filters_with_recency(None, 30)
        cutoff_str = result["must"][0]["range"]["gte"]
        cutoff = datetime.fromisoformat(cutoff_str)

        # A document modified 20 days ago should be included
        recent_doc_time = datetime.now(timezone.utc) - timedelta(days=20)
        assert recent_doc_time > cutoff

        # A document modified 40 days ago should be excluded
        old_doc_time = datetime.now(timezone.utc) - timedelta(days=40)
        assert old_doc_time < cutoff

    def test_quarterly_documents(self):
        """Test retrieving documents from last 90 days."""
        result = _build_filters_with_recency(None, 90)
        cutoff_str = result["must"][0]["range"]["gte"]
        cutoff = datetime.fromisoformat(cutoff_str)

        # A document modified 60 days ago should be included
        recent_doc_time = datetime.now(timezone.utc) - timedelta(days=60)
        assert recent_doc_time > cutoff

        # A document modified 100 days ago should be excluded
        old_doc_time = datetime.now(timezone.utc) - timedelta(days=100)
        assert old_doc_time < cutoff


class TestFilterEdgeCases:
    """Test edge cases for filter handling."""

    def test_empty_base_filters_dict(self):
        """Test with empty base filters dictionary."""
        result = _build_filters_with_recency({}, 7)

        assert result is not None
        assert "must" in result
        assert len(result["must"]) == 1
        assert result["must"][0]["key"] == "modified_at"

    def test_base_filters_with_no_must(self):
        """Test base filters that don't contain 'must' clause."""
        base = {"should": [{"key": "tags", "match": {"any": ["python"]}}]}
        result = _build_filters_with_recency(base, 7)

        assert result is not None
        assert "must" in result
        assert "should" in result
        assert len(result["must"]) == 1
        assert result["must"][0]["key"] == "modified_at"

    def test_recency_one_day(self):
        """Test recency filter for just 1 day."""
        result = _build_filters_with_recency(None, 1)

        assert result is not None
        cutoff_str = result["must"][0]["range"]["gte"]
        cutoff = datetime.fromisoformat(cutoff_str)
        expected_cutoff = datetime.now(timezone.utc) - timedelta(days=1)

        assert abs((cutoff - expected_cutoff).total_seconds()) < 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
