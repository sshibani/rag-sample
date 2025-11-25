"""Entity extraction for knowledge graph population during ingestion."""

from __future__ import annotations

import threading
from typing import List, Optional, Set

from config.settings import get_settings
from graph.types import ChunkEntities, ExtractedEntity
from utils.logging import get_logger

LOGGER = get_logger("graph_entity_extractor")

_NLP_MODEL = None
_NLP_MODEL_LOCK = threading.Lock()


def _load_spacy_model():
    """Lazy load spaCy model for entity extraction (thread-safe)."""
    global _NLP_MODEL
    if _NLP_MODEL is None:
        with _NLP_MODEL_LOCK:
            # Double-check after acquiring lock
            if _NLP_MODEL is None:
                try:
                    import spacy

                    try:
                        _NLP_MODEL = spacy.load("en_core_web_sm")
                        LOGGER.info("Loaded spaCy model: en_core_web_sm")
                    except OSError:
                        LOGGER.warning(
                            "spaCy model 'en_core_web_sm' not found. "
                            "Install with: python -m spacy download en_core_web_sm"
                        )
                        _NLP_MODEL = None
                except ImportError:
                    LOGGER.warning("spaCy not installed. Entity extraction disabled.")
                    _NLP_MODEL = None
    return _NLP_MODEL


class GraphEntityExtractor:
    """
    Extract entities from text for knowledge graph population.

    Extends the query-time entity extractor with:
    - Character position tracking
    - Configurable entity types
    - Batch processing support
    - Concept extraction (noun phrases)
    """

    def __init__(
        self,
        entity_types: Optional[Set[str]] = None,
        extract_concepts: bool = False,
        text_preview_length: int = 200,
    ):
        settings = get_settings()

        if entity_types is None:
            type_str = settings.graph_entity_types
            entity_types = {t.strip().upper() for t in type_str.split(",")}

        self.entity_types = entity_types
        self.extract_concepts = extract_concepts or settings.graph_concept_extraction_enabled
        self.text_preview_length = text_preview_length

        LOGGER.info(
            "GraphEntityExtractor initialized: types=%s, concepts=%s",
            self.entity_types,
            self.extract_concepts,
        )

    def _normalize_entity(self, name: str) -> str:
        """Normalize entity name for deduplication."""
        normalized = " ".join(name.lower().strip().split())
        return normalized

    def extract_from_text(self, text: str) -> List[ExtractedEntity]:
        """Extract entities from text."""
        nlp = _load_spacy_model()
        if nlp is None:
            return []

        try:
            doc = nlp(text)
            entities: List[ExtractedEntity] = []
            seen: Set[str] = set()

            for ent in doc.ents:
                if ent.label_ in self.entity_types:
                    normalized = self._normalize_entity(ent.text)
                    key = f"{normalized}:{ent.label_}"

                    if key not in seen:
                        seen.add(key)
                        entities.append(
                            ExtractedEntity(
                                name=ent.text,
                                type=ent.label_,
                                normalized_name=normalized,
                                start_char=ent.start_char,
                                end_char=ent.end_char,
                            )
                        )

            if self.extract_concepts:
                for chunk in doc.noun_chunks:
                    if len(chunk.text.split()) >= 2:
                        normalized = self._normalize_entity(chunk.text)
                        key = f"{normalized}:CONCEPT"

                        if key not in seen:
                            seen.add(key)
                            entities.append(
                                ExtractedEntity(
                                    name=chunk.text,
                                    type="CONCEPT",
                                    normalized_name=normalized,
                                    start_char=chunk.start_char,
                                    end_char=chunk.end_char,
                                )
                            )

            return entities

        except Exception as exc:
            LOGGER.warning("Entity extraction failed: %s", exc)
            return []

    def extract_from_chunk(
        self,
        chunk_uuid: str,
        doc_id: str,
        chunk_id: int,
        text: str,
    ) -> ChunkEntities:
        """Extract entities from a chunk."""
        entities = self.extract_from_text(text)
        text_preview = text[: self.text_preview_length]

        return ChunkEntities(
            chunk_uuid=chunk_uuid,
            doc_id=doc_id,
            chunk_id=chunk_id,
            text_preview=text_preview,
            entities=entities,
        )

    def extract_batch(
        self,
        chunks: List[dict],
    ) -> List[ChunkEntities]:
        """Extract entities from multiple chunks."""
        results: List[ChunkEntities] = []

        for chunk in chunks:
            try:
                chunk_entities = self.extract_from_chunk(
                    chunk_uuid=chunk["chunk_uuid"],
                    doc_id=chunk["doc_id"],
                    chunk_id=chunk["chunk_id"],
                    text=chunk["text"],
                )
                results.append(chunk_entities)
            except Exception as exc:
                LOGGER.warning(
                    "Failed to extract entities from chunk %s: %s",
                    chunk.get("chunk_uuid"),
                    exc,
                )

        LOGGER.info(
            "Extracted entities from %d/%d chunks",
            len(results),
            len(chunks),
        )
        return results


_extractor: Optional[GraphEntityExtractor] = None
_extractor_lock = threading.Lock()


def get_entity_extractor() -> GraphEntityExtractor:
    """Get or create the entity extractor singleton (thread-safe)."""
    global _extractor
    if _extractor is None:
        with _extractor_lock:
            # Double-check after acquiring lock
            if _extractor is None:
                _extractor = GraphEntityExtractor()
    return _extractor


__all__ = [
    "GraphEntityExtractor",
    "get_entity_extractor",
]
