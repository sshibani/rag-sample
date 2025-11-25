"""Tests for graph entity extraction."""

import pytest

from graph.entity_extractor import GraphEntityExtractor
from graph.types import ExtractedEntity, ChunkEntities


class TestGraphEntityExtractor:
    """Test GraphEntityExtractor class."""

    def test_extract_person_entity(self):
        """Test extraction of PERSON entities."""
        extractor = GraphEntityExtractor(entity_types={"PERSON"})
        entities = extractor.extract_from_text("Steve Jobs founded Apple.")

        assert len(entities) >= 1
        names = [e.name for e in entities]
        assert "Steve Jobs" in names

    def test_extract_org_entity(self):
        """Test extraction of ORG entities."""
        extractor = GraphEntityExtractor(entity_types={"ORG"})
        entities = extractor.extract_from_text("Google is a technology company.")

        assert len(entities) >= 1
        names = [e.name for e in entities]
        assert "Google" in names

    def test_extract_multiple_entity_types(self):
        """Test extraction of multiple entity types."""
        extractor = GraphEntityExtractor(entity_types={"PERSON", "ORG", "GPE"})
        entities = extractor.extract_from_text(
            "Elon Musk runs Tesla in California."
        )

        types = {e.type for e in entities}
        assert len(types) >= 1

    def test_entity_normalization(self):
        """Test entity name normalization."""
        extractor = GraphEntityExtractor()
        normalized = extractor._normalize_entity("  Steve  Jobs  ")
        assert normalized == "steve jobs"

    def test_extract_from_chunk(self):
        """Test extraction with chunk metadata."""
        extractor = GraphEntityExtractor(entity_types={"PERSON", "ORG"})
        result = extractor.extract_from_chunk(
            chunk_uuid="test-uuid-123",
            doc_id="doc:abc",
            chunk_id=0,
            text="Apple was founded by Steve Jobs.",
        )

        assert result.chunk_uuid == "test-uuid-123"
        assert result.doc_id == "doc:abc"
        assert result.chunk_id == 0
        assert len(result.text_preview) <= 200

    def test_text_preview_truncation(self):
        """Test text preview is truncated."""
        extractor = GraphEntityExtractor(text_preview_length=50)
        long_text = "A" * 200
        result = extractor.extract_from_chunk(
            chunk_uuid="test",
            doc_id="doc",
            chunk_id=0,
            text=long_text,
        )
        assert len(result.text_preview) == 50

    def test_deduplication_within_text(self):
        """Test entities are deduplicated within same text."""
        extractor = GraphEntityExtractor(entity_types={"PERSON"})
        entities = extractor.extract_from_text(
            "Steve Jobs said hello. Steve Jobs said goodbye."
        )

        steve_count = sum(1 for e in entities if "steve jobs" in e.normalized_name)
        assert steve_count == 1

    def test_empty_text(self):
        """Test extraction from empty text."""
        extractor = GraphEntityExtractor()
        entities = extractor.extract_from_text("")
        assert entities == []

    def test_no_entities(self):
        """Test extraction when no entities present."""
        extractor = GraphEntityExtractor(entity_types={"PERSON"})
        entities = extractor.extract_from_text("The sky is blue.")
        assert isinstance(entities, list)

    def test_extract_batch(self):
        """Test batch extraction."""
        extractor = GraphEntityExtractor(entity_types={"PERSON", "ORG"})
        chunks = [
            {
                "chunk_uuid": "uuid-1",
                "doc_id": "doc:1",
                "chunk_id": 0,
                "text": "Microsoft was founded by Bill Gates.",
            },
            {
                "chunk_uuid": "uuid-2",
                "doc_id": "doc:1",
                "chunk_id": 1,
                "text": "Google is headquartered in California.",
            },
        ]

        results = extractor.extract_batch(chunks)
        assert len(results) == 2
        assert results[0].chunk_uuid == "uuid-1"
        assert results[1].chunk_uuid == "uuid-2"


class TestExtractedEntity:
    """Test ExtractedEntity dataclass."""

    def test_create_entity(self):
        """Test creating an ExtractedEntity."""
        entity = ExtractedEntity(
            name="Steve Jobs",
            type="PERSON",
            normalized_name="steve jobs",
            start_char=0,
            end_char=10,
        )
        assert entity.name == "Steve Jobs"
        assert entity.type == "PERSON"
        assert entity.normalized_name == "steve jobs"

    def test_default_positions(self):
        """Test default position values."""
        entity = ExtractedEntity(
            name="Test",
            type="ORG",
            normalized_name="test",
        )
        assert entity.start_char == 0
        assert entity.end_char == 0


class TestChunkEntities:
    """Test ChunkEntities dataclass."""

    def test_create_chunk_entities(self):
        """Test creating ChunkEntities."""
        chunk_entities = ChunkEntities(
            chunk_uuid="uuid-123",
            doc_id="doc:abc",
            chunk_id=5,
            text_preview="Sample text...",
            entities=[],
        )
        assert chunk_entities.chunk_uuid == "uuid-123"
        assert chunk_entities.doc_id == "doc:abc"
        assert chunk_entities.chunk_id == 5

    def test_default_entities(self):
        """Test default empty entities list."""
        chunk_entities = ChunkEntities(
            chunk_uuid="uuid-123",
            doc_id="doc:abc",
            chunk_id=0,
            text_preview="text",
        )
        assert chunk_entities.entities == []
