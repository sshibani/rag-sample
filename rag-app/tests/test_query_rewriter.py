"""Tests for query rewriting."""

from __future__ import annotations

import pytest
from unittest.mock import Mock

from retrieval.rewriter import (
    HeuristicRewriter,
    LLMRewriter,
    build_acronym_dict_from_corpus,
)


class TestHeuristicRewriter:
    """Test heuristic query rewriter."""

    def test_no_rewrite_empty_dict(self):
        """Test that query is unchanged with empty acronym dict."""
        rewriter = HeuristicRewriter()
        query = "What is ML?"
        result = rewriter.rewrite(query)
        assert result == query

    def test_acronym_expansion(self):
        """Test acronym expansion."""
        acronym_dict = {"ML": "Machine Learning", "AI": "Artificial Intelligence"}
        rewriter = HeuristicRewriter(acronym_dict=acronym_dict)

        query = "What is ML and AI?"
        result = rewriter.rewrite(query)

        assert "Machine Learning" in result
        assert "Artificial Intelligence" in result

    def test_context_addition(self):
        """Test adding conversation context."""
        rewriter = HeuristicRewriter()

        query = "What about transformers?"
        context = ["We were discussing neural networks"]

        result = rewriter.rewrite(query, context=context)

        assert "Context:" in result
        assert "neural networks" in result
        assert "Question:" in result
        assert "transformers" in result

    def test_update_acronyms(self):
        """Test updating acronym dictionary."""
        rewriter = HeuristicRewriter(acronym_dict={"ML": "Machine Learning"})

        rewriter.update_acronyms({"AI": "Artificial Intelligence"})

        query = "What is AI?"
        result = rewriter.rewrite(query)

        assert "Artificial Intelligence" in result


class TestLLMRewriter:
    """Test LLM-based query rewriter."""

    def test_llm_rewrite_success(self):
        """Test successful LLM rewrite."""
        mock_llm = Mock()
        mock_llm.generate.return_value = "What are the applications of machine learning?"

        rewriter = LLMRewriter(llm=mock_llm)

        query = "ML applications?"
        result = rewriter.rewrite(query)

        assert result == "What are the applications of machine learning?"
        mock_llm.generate.assert_called_once()

    def test_llm_rewrite_failure_fallback(self):
        """Test that original query is returned on LLM failure."""
        mock_llm = Mock()
        mock_llm.generate.side_effect = Exception("API Error")

        rewriter = LLMRewriter(llm=mock_llm)

        query = "ML applications?"
        result = rewriter.rewrite(query)

        # Should fall back to original query
        assert result == query

    def test_llm_rewrite_with_context(self):
        """Test LLM rewrite with conversation context."""
        mock_llm = Mock()
        mock_llm.generate.return_value = "What are the architectures of transformers in NLP?"

        rewriter = LLMRewriter(llm=mock_llm)

        query = "What about transformers?"
        context = ["We discussed neural networks", "Focused on NLP"]

        result = rewriter.rewrite(query, context=context)

        # Check that generate was called with context in prompt
        call_args = mock_llm.generate.call_args
        prompt = call_args[0][0][0]["content"]
        assert "context" in prompt.lower()
        assert result != query


class TestAcronymDictBuilder:
    """Test acronym dictionary building from corpus."""

    def test_build_from_corpus(self):
        """Test building acronym dict from corpus."""
        corpus = [
            "Machine Learning (ML) is a subset of Artificial Intelligence (AI).",
            "ML algorithms learn from data.",
            "Natural Language Processing (NLP) uses ML techniques.",
        ]

        acronym_dict = build_acronym_dict_from_corpus(corpus, min_freq=1)

        assert "ML" in acronym_dict
        assert acronym_dict["ML"] == "Machine Learning"
        assert "AI" in acronym_dict
        assert "NLP" in acronym_dict

    def test_frequency_filtering(self):
        """Test that low-frequency acronyms are filtered out."""
        corpus = [
            "Machine Learning (ML) is important.",
            "Machine Learning (ML) is used everywhere.",
            "Random Acronym (RA) appears once.",
        ]

        # ML appears twice, RA appears once
        acronym_dict = build_acronym_dict_from_corpus(corpus, min_freq=2)

        assert "ML" in acronym_dict
        assert "RA" not in acronym_dict  # Filtered out due to low frequency

    def test_invalid_acronyms_filtered(self):
        """Test that invalid acronyms (not matching first letters) are filtered."""
        corpus = [
            "Machine Learning (XYZ) is a field.",  # XYZ doesn't match ML
        ]

        acronym_dict = build_acronym_dict_from_corpus(corpus, min_freq=1)

        # XYZ should not be added because it doesn't match first letters
        assert "XYZ" not in acronym_dict

    def test_empty_corpus(self):
        """Test with empty corpus."""
        acronym_dict = build_acronym_dict_from_corpus([], min_freq=1)
        assert len(acronym_dict) == 0


class TestRewriterIntegration:
    """Integration tests for query rewriting."""

    def test_heuristic_rewriter_no_changes(self):
        """Test that heuristic rewriter handles queries with no acronyms."""
        rewriter = HeuristicRewriter()

        query = "What is the capital of France?"
        result = rewriter.rewrite(query)

        assert result == query

    def test_mixed_acronyms_and_context(self):
        """Test rewriter with both acronyms and context."""
        acronym_dict = {"NLP": "Natural Language Processing"}
        rewriter = HeuristicRewriter(acronym_dict=acronym_dict)

        query = "How does NLP work?"
        context = ["We discussed machine learning models"]

        result = rewriter.rewrite(query, context=context)

        assert "Natural Language Processing" in result
        assert "machine learning models" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
