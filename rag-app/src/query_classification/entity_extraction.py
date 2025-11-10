"""Entity extraction and expansion for query classification."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Set

from utils.logging import get_logger

LOGGER = get_logger("entity_extraction")

# Lazy import for spaCy (only loaded when needed)
_NLP_MODEL = None


def _load_spacy_model():
    """Lazy load spaCy model."""
    global _NLP_MODEL
    if _NLP_MODEL is None:
        try:
            import spacy

            # Try to load the model
            try:
                _NLP_MODEL = spacy.load("en_core_web_sm")
            except OSError:
                LOGGER.warning(
                    "spaCy model 'en_core_web_sm' not found. "
                    "Entity extraction will be disabled. "
                    "Install with: python -m spacy download en_core_web_sm"
                )
                _NLP_MODEL = None
        except ImportError:
            LOGGER.warning(
                "spaCy not installed. Entity extraction will be disabled. "
                "Install with: pip install spacy"
            )
            _NLP_MODEL = None
    return _NLP_MODEL


class EntityExtractor:
    """
    Extract named entities from queries using spaCy.

    Target: <5ms latency, 80%+ entity recall
    """

    # Entity types to extract
    RELEVANT_ENTITY_TYPES = {
        "PERSON",
        "ORG",
        "GPE",  # Geopolitical entity
        "PRODUCT",
        "EVENT",
        "WORK_OF_ART",
        "LAW",
        "LANGUAGE",
        "DATE",
        "TIME",
        "MONEY",
        "QUANTITY",
        "ORDINAL",
        "CARDINAL",
    }

    def __init__(self, expansion_dict_path: Optional[str] = None):
        """
        Initialize entity extractor.

        Args:
            expansion_dict_path: Path to JSON file with entity expansions/aliases
        """
        self._expansion_dict: Dict[str, List[str]] = {}
        if expansion_dict_path:
            self._load_expansion_dict(expansion_dict_path)

    def _load_expansion_dict(self, path: str) -> None:
        """Load entity expansion dictionary from JSON."""
        try:
            dict_path = Path(path)
            if dict_path.exists():
                with open(dict_path) as f:
                    self._expansion_dict = json.load(f)
                LOGGER.info("Loaded entity expansion dict with %d entries", len(self._expansion_dict))
            else:
                LOGGER.warning("Entity expansion dict not found at %s", path)
        except Exception as exc:
            LOGGER.warning("Failed to load entity expansion dict: %s", exc)

    def extract(self, query: str) -> List[str]:
        """
        Extract named entities from query.

        Args:
            query: User query text

        Returns:
            List of entity text spans
        """
        nlp = _load_spacy_model()
        if nlp is None:
            # Return empty list if spaCy not available
            return []

        try:
            doc = nlp(query)
            entities: Set[str] = set()

            for ent in doc.ents:
                if ent.label_ in self.RELEVANT_ENTITY_TYPES:
                    entities.add(ent.text)

            return sorted(entities)
        except Exception as exc:
            LOGGER.warning("Entity extraction failed: %s", exc)
            return []

    def expand_entities(self, entities: List[str]) -> List[str]:
        """
        Expand entities with aliases and acronyms.

        Args:
            entities: List of entity text spans

        Returns:
            Expanded list including aliases
        """
        expanded: Set[str] = set(entities)

        for entity in entities:
            # Normalize entity for lookup
            entity_lower = entity.lower().strip()

            # Check expansion dictionary
            if entity_lower in self._expansion_dict:
                expanded.update(self._expansion_dict[entity_lower])

            # Simple acronym expansion (e.g., "ML" -> "machine learning")
            if entity.isupper() and len(entity) <= 5:
                # Look for acronym in expansion dict
                if entity_lower in self._expansion_dict:
                    expanded.update(self._expansion_dict[entity_lower])

        return sorted(expanded)

    def extract_and_expand(self, query: str) -> List[str]:
        """
        Extract entities and expand with aliases.

        Args:
            query: User query text

        Returns:
            List of entities with expansions
        """
        entities = self.extract(query)
        return self.expand_entities(entities)
