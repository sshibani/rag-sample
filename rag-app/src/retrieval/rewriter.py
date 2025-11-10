"""Query rewriting for improved retrieval recall."""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Protocol

from llm.base import LLM
from utils.logging import get_logger

LOGGER = get_logger("rewriter")


class QueryRewriter(Protocol):
    """Protocol for query rewriters."""

    def rewrite(self, query: str, *, context: Optional[List[str]] = None) -> str:
        """
        Rewrite a query for improved retrieval.

        Args:
            query: Original query
            context: Optional conversation context (recent turns)

        Returns:
            Rewritten query
        """
        ...


class HeuristicRewriter:
    """
    Heuristic query rewriter using acronym expansion and context injection.

    This rewriter uses simple heuristics:
    - Expands known acronyms found in the corpus
    - Optionally includes recent conversation context
    """

    def __init__(self, *, acronym_dict: Optional[Dict[str, str]] = None):
        """
        Initialize heuristic rewriter.

        Args:
            acronym_dict: Dictionary mapping acronyms to full forms
        """
        self.acronym_dict = acronym_dict or {}

    def rewrite(self, query: str, *, context: Optional[List[str]] = None) -> str:
        """
        Rewrite query using heuristics.

        Args:
            query: Original query
            context: Optional conversation context

        Returns:
            Rewritten query with expanded acronyms and context
        """
        rewritten = query

        # Expand acronyms
        if self.acronym_dict:
            rewritten = self._expand_acronyms(rewritten)

        # Add context if provided
        if context:
            rewritten = self._add_context(rewritten, context)

        if rewritten != query:
            LOGGER.info("Query rewritten: '%s' → '%s'", query, rewritten)

        return rewritten

    def _expand_acronyms(self, query: str) -> str:
        """
        Expand known acronyms in the query.

        Args:
            query: Original query

        Returns:
            Query with expanded acronyms
        """
        words = query.split()
        expanded_words = []

        for word in words:
            # Remove punctuation for matching
            clean_word = re.sub(r'[^\w\s]', '', word)

            if clean_word.upper() in self.acronym_dict:
                # Expand acronym
                expansion = self.acronym_dict[clean_word.upper()]
                expanded_words.append(f"{word} ({expansion})")
            else:
                expanded_words.append(word)

        return " ".join(expanded_words)

    def _add_context(self, query: str, context: List[str]) -> str:
        """
        Add conversation context to the query.

        Args:
            query: Original query
            context: List of recent conversation turns

        Returns:
            Query with context prepended
        """
        # Take last 2 turns for context
        recent_context = context[-2:] if len(context) > 2 else context

        if recent_context:
            context_str = " ".join(recent_context)
            # Limit context length to avoid overly long queries
            if len(context_str) > 200:
                context_str = context_str[:200] + "..."

            return f"Context: {context_str}. Question: {query}"

        return query

    def update_acronyms(self, new_acronyms: Dict[str, str]) -> None:
        """
        Update the acronym dictionary.

        Args:
            new_acronyms: New acronyms to add/update
        """
        self.acronym_dict.update(new_acronyms)


class LLMRewriter:
    """
    LLM-based query rewriter for more sophisticated rewriting.

    Uses an LLM to rewrite queries for improved retrieval, considering:
    - Query intent clarification
    - Synonym expansion
    - Context incorporation
    """

    def __init__(self, llm: LLM):
        """
        Initialize LLM rewriter.

        Args:
            llm: LLM instance for rewriting
        """
        self.llm = llm

    def rewrite(self, query: str, *, context: Optional[List[str]] = None) -> str:
        """
        Rewrite query using LLM.

        Args:
            query: Original query
            context: Optional conversation context

        Returns:
            LLM-rewritten query
        """
        prompt = self._build_rewrite_prompt(query, context)

        try:
            rewritten = self.llm.generate([{"role": "user", "content": prompt}])
            # Clean up response (remove quotes, extra whitespace)
            rewritten = rewritten.strip().strip('"\'')

            if rewritten and rewritten != query:
                LOGGER.info("LLM rewrote query: '%s' → '%s'", query, rewritten)
                return rewritten
            else:
                LOGGER.debug("LLM returned unchanged or empty query, using original")
                return query

        except Exception as exc:
            LOGGER.warning("LLM rewrite failed: %s. Using original query.", exc)
            return query

    def _build_rewrite_prompt(self, query: str, context: Optional[List[str]]) -> str:
        """
        Build prompt for LLM query rewriting.

        Args:
            query: Original query
            context: Optional conversation context

        Returns:
            Prompt for LLM
        """
        prompt_parts = [
            "Rewrite the following search query to improve retrieval from a knowledge base.",
            "Make the query more specific and informative.",
            "Return ONLY the rewritten query, no explanation.",
        ]

        if context:
            recent_context = context[-2:] if len(context) > 2 else context
            prompt_parts.append(f"\nConversation context:\n{chr(10).join(recent_context)}")

        prompt_parts.append(f"\nOriginal query: {query}")
        prompt_parts.append("\nRewritten query:")

        return "\n".join(prompt_parts)


def build_acronym_dict_from_corpus(corpus_texts: List[str], *, min_freq: int = 2) -> Dict[str, str]:
    """
    Build acronym dictionary from corpus by detecting potential acronyms.

    Simple heuristic: looks for patterns like "Machine Learning (ML)" and extracts
    the mapping ML -> Machine Learning.

    Args:
        corpus_texts: List of text documents from corpus
        min_freq: Minimum frequency for an acronym to be included

    Returns:
        Dictionary mapping acronyms to their expansions
    """
    acronym_dict: Dict[str, str] = {}
    acronym_counts: Dict[str, int] = {}

    # Pattern to match "Full Form (ACRONYM)" or "Full Form (A.C.R.O.N.Y.M.)"
    pattern = re.compile(r'([A-Z][a-z\s]+(?:[A-Z][a-z\s]+)*)\s*\(([A-Z]{2,}(?:\.[A-Z])*)\)')

    for text in corpus_texts:
        # Limit text length to avoid processing extremely long documents
        text_sample = text[:5000] if len(text) > 5000 else text

        matches = pattern.findall(text_sample)

        for full_form, acronym in matches:
            full_form = full_form.strip()
            acronym = acronym.replace('.', '')  # Remove dots from A.C.R.O.N.Y.M

            # Validate: acronym should match first letters of full form words
            words = full_form.split()
            expected_acronym = ''.join(word[0].upper() for word in words)

            if acronym == expected_acronym:
                acronym_counts[acronym] = acronym_counts.get(acronym, 0) + 1
                # Keep the longest full form if multiple matches
                if acronym not in acronym_dict or len(full_form) > len(acronym_dict[acronym]):
                    acronym_dict[acronym] = full_form

    # Filter by minimum frequency
    filtered_dict = {
        acronym: full_form
        for acronym, full_form in acronym_dict.items()
        if acronym_counts.get(acronym, 0) >= min_freq
    }

    LOGGER.info("Built acronym dictionary with %d entries", len(filtered_dict))
    return filtered_dict


__all__ = [
    "QueryRewriter",
    "HeuristicRewriter",
    "LLMRewriter",
    "build_acronym_dict_from_corpus",
]
