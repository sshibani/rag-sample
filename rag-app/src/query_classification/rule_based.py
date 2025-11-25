"""Rule-based query classifier using pattern matching and heuristics."""

from __future__ import annotations

import re
from typing import Dict, List, Tuple

from query_classification.types import ClassificationResult, QueryType


class RuleBasedClassifier:
    """
    Fast rule-based query classifier using keyword patterns.

    Target: <5ms latency, >75% accuracy
    """

    # Pattern definitions for each query type
    FACTUAL_PATTERNS = [
        r"\bwho\s+(is|are|was|were|invented|created|discovered|founded|wrote|made|built)\b",
        r"\bwhat\s+(is|are|was|were)\b",
        r"\bwhen\s+(is|are|was|were|did|does|was\s+\w+\s+created|was\s+\w+\s+invented)\b",
        r"\bwhere\s+(is|are|was|were|did)\b",
        r"\bdefine\b",
        r"\bdefinition\s+of\b",
        r"\bmeaning\s+of\b",
        r"\bwhich\s+(is|are)\b",
        r"\blist\s+(the|all)\b",
        r"\bname\s+(the|all)\b",
    ]

    ANALYTICAL_PATTERNS = [
        r"\bwhy\s+(is|are|does|do|did|would|should)\b",
        r"\bhow\s+(does|do|did|is|are)\b",
        r"\bexplain\b",
        r"\bwhat\s+causes\b",
        r"\bwhat\s+leads\s+to\b",
        r"\bwhat\s+results\s+in\b",
        r"\breason\s+for\b",
        r"\bimpact\s+of\b",
        r"\beffect\s+of\b",
        r"\brelationship\s+between\b",
        r"\bcorrelation\s+between\b",
    ]

    PROCEDURAL_PATTERNS = [
        r"\bhow\s+to\b",
        r"\bhow\s+can\s+i\b",
        r"\bhow\s+do\s+i\b",
        r"\bsteps\s+to\b",
        r"\bprocess\s+(for|of)\b",
        r"\bprocedure\s+(for|to)\b",
        r"\binstructions\s+(for|to)\b",
        r"\bguide\s+(for|to)\b",
        r"\btutorial\s+on\b",
        r"\bwalkthrough\b",
    ]

    COMPARATIVE_PATTERNS = [
        r"\bcompare\b",
        r"\bcomparison\s+(of|between)\b",
        r"\bdifference\s+between\b",
        r"\bsimilarities\s+(and\s+)?differences\b",
        r"\bversus\b",
        r"\bvs\.?\b",
        r"\bbetter\s+than\b",
        r"\bworse\s+than\b",
        r"\badvantages\s+and\s+disadvantages\b",
        r"\bpros\s+and\s+cons\b",
        r"\bcontrast\b",
    ]

    EXPLORATORY_PATTERNS = [
        r"\btell\s+me\s+about\b",
        r"\bgive\s+me\s+an\s+overview\b",
        r"\bsummary\s+of\b",
        r"\bsummarize\b",
        r"\bwhat\s+do\s+you\s+know\s+about\b",
        r"\binformation\s+about\b",
        r"\blearn\s+about\b",
        r"\bexplore\b",
        r"\bbackground\s+on\b",
        r"\bcontext\s+(for|of)\b",
    ]

    def __init__(self):
        """Initialize classifier with compiled patterns."""
        self._factual_regex = [re.compile(p, re.IGNORECASE) for p in self.FACTUAL_PATTERNS]
        self._analytical_regex = [re.compile(p, re.IGNORECASE) for p in self.ANALYTICAL_PATTERNS]
        self._procedural_regex = [re.compile(p, re.IGNORECASE) for p in self.PROCEDURAL_PATTERNS]
        self._comparative_regex = [re.compile(p, re.IGNORECASE) for p in self.COMPARATIVE_PATTERNS]
        self._exploratory_regex = [re.compile(p, re.IGNORECASE) for p in self.EXPLORATORY_PATTERNS]

    def classify(self, query: str) -> ClassificationResult:
        """
        Classify query using rule-based pattern matching.

        Args:
            query: User query text

        Returns:
            ClassificationResult with query_type, confidence, and features
        """
        query_lower = query.lower().strip()

        # Count pattern matches for each type
        scores: Dict[QueryType, int] = {
            QueryType.FACTUAL: self._count_matches(query_lower, self._factual_regex),
            QueryType.ANALYTICAL: self._count_matches(query_lower, self._analytical_regex),
            QueryType.PROCEDURAL: self._count_matches(query_lower, self._procedural_regex),
            QueryType.COMPARATIVE: self._count_matches(query_lower, self._comparative_regex),
            QueryType.EXPLORATORY: self._count_matches(query_lower, self._exploratory_regex),
        }

        # Apply heuristics for additional signals
        scores = self._apply_heuristics(query_lower, scores)

        # Determine query type and confidence
        query_type, confidence = self._compute_classification(scores, query_lower)

        # Extract features for debugging
        features = {
            "pattern_scores": {qt.value: score for qt, score in scores.items()},
            "query_length": len(query.split()),
            "has_question_mark": "?" in query,
        }

        return ClassificationResult(
            query_type=query_type,
            confidence=confidence,
            entities=[],  # Will be populated by entity extractor
            features=features,
        )

    def _count_matches(self, query: str, patterns: List[re.Pattern]) -> int:
        """Count how many patterns match the query."""
        return sum(1 for pattern in patterns if pattern.search(query))

    def _apply_heuristics(self, query: str, scores: Dict[QueryType, int]) -> Dict[QueryType, int]:
        """
        Apply additional heuristics to refine scores.

        Args:
            query: Lowercased query
            scores: Current pattern match scores

        Returns:
            Updated scores
        """
        # Boost procedural if query ends with "?"
        if query.endswith("?") and "how" in query:
            scores[QueryType.PROCEDURAL] += 1

        # Boost analytical for causal questions
        if any(word in query for word in ["because", "since", "therefore", "thus"]):
            scores[QueryType.ANALYTICAL] += 1

        # Boost comparative if multiple entities mentioned (simple heuristic)
        if " and " in query or " or " in query:
            scores[QueryType.COMPARATIVE] += 1

        # Boost exploratory for broad, short queries without specific patterns
        if len(query.split()) <= 5 and sum(scores.values()) == 0:
            scores[QueryType.EXPLORATORY] += 2

        return scores

    # Priority order for tie-breaking (higher index = higher priority)
    _TYPE_PRIORITY = {
        QueryType.EXPLORATORY: 0,
        QueryType.FACTUAL: 1,
        QueryType.COMPARATIVE: 2,
        QueryType.PROCEDURAL: 3,
        QueryType.ANALYTICAL: 4,  # Analytical takes precedence in ties
    }

    def _compute_classification(
        self,
        scores: Dict[QueryType, int],
        query: str,
    ) -> Tuple[QueryType, float]:
        """
        Determine final query type and confidence from scores.

        Args:
            scores: Pattern match scores per query type
            query: Original query (for fallback logic)

        Returns:
            (QueryType, confidence) tuple
        """
        total_score = sum(scores.values())

        # If no patterns matched, default to EXPLORATORY with low confidence
        if total_score == 0:
            return QueryType.EXPLORATORY, 0.4

        # Find query type with highest score (use priority for tie-breaking)
        max_type: QueryType = max(
            scores,
            key=lambda k: (scores[k], self._TYPE_PRIORITY.get(k, 0))
        )
        max_score = scores[max_type]

        # Confidence based on score proportion
        confidence = min(max_score / max(total_score, 1), 1.0)

        # Boost confidence if score is significantly higher than others
        second_max = sorted(scores.values(), reverse=True)[1] if len(scores) > 1 else 0
        if max_score > second_max * 2:
            confidence = min(confidence * 1.2, 1.0)

        # Ensure minimum confidence for clear matches
        if max_score >= 2:
            confidence = max(confidence, 0.7)

        return max_type, round(confidence, 2)
