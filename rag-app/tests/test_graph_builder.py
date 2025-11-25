"""Tests for knowledge graph builder."""

import pytest
from unittest.mock import patch, MagicMock

from data.chunkers import Chunk
from graph.graph_builder import KnowledgeGraphBuilder, build_graph_from_chunks
from graph.types import GraphBuildResult, DocumentNode


class TestKnowledgeGraphBuilder:
    """Test KnowledgeGraphBuilder class."""

    @pytest.fixture
    def mock_settings_disabled(self):
        """Mock settings with Neo4j disabled."""
        with patch("graph.graph_builder.get_settings") as mock:
            settings = MagicMock()
            settings.neo4j_enabled = False
            settings.graph_entity_extraction_enabled = True
            settings.graph_batch_size = 100
            mock.return_value = settings
            yield settings

    @pytest.fixture
    def mock_settings_enabled(self):
        """Mock settings with Neo4j enabled."""
        with patch("graph.graph_builder.get_settings") as mock:
            settings = MagicMock()
            settings.neo4j_enabled = True
            settings.graph_entity_extraction_enabled = True
            settings.graph_batch_size = 100
            mock.return_value = settings
            yield settings

    @pytest.fixture
    def mock_neo4j(self):
        """Mock Neo4j operations."""
        with patch("graph.graph_builder.execute_write") as mock_write:
            mock_write.return_value = {"nodes_created": 1, "relationships_created": 1}
            yield mock_write

    @pytest.fixture
    def mock_schema(self):
        """Mock schema ensure."""
        with patch("graph.graph_builder.ensure_schema") as mock:
            mock.return_value = {"constraints_created": 0, "indexes_created": 0}
            yield mock

    @pytest.fixture
    def mock_extractor(self):
        """Mock entity extractor."""
        with patch("graph.graph_builder.get_entity_extractor") as mock:
            extractor = MagicMock()
            extractor.extract_from_chunk.return_value = MagicMock(
                text_preview="test preview",
                entities=[],
            )
            mock.return_value = extractor
            yield extractor

    @pytest.fixture
    def sample_chunks(self):
        """Create sample chunks for testing."""
        return [
            Chunk(
                id="uuid-1",
                text="Apple Inc. was founded by Steve Jobs in Cupertino.",
                metadata={
                    "doc_id": "doc:abc123",
                    "chunk_id": "0",
                    "file_name": "test.txt",
                    "file_hash": "hash123",
                    "source": "local",
                    "ingest_time": "2024-01-01T00:00:00Z",
                },
            ),
            Chunk(
                id="uuid-2",
                text="Google is headquartered in Mountain View.",
                metadata={
                    "doc_id": "doc:abc123",
                    "chunk_id": "1",
                    "file_name": "test.txt",
                    "file_hash": "hash123",
                    "source": "local",
                    "ingest_time": "2024-01-01T00:00:00Z",
                },
            ),
        ]

    def test_builder_disabled_neo4j(self, mock_settings_disabled, sample_chunks):
        """Test builder returns empty result when Neo4j disabled."""
        builder = KnowledgeGraphBuilder()
        result = builder.build_from_chunks(sample_chunks)

        assert result.documents_created == 0
        assert result.chunks_created == 0
        assert result.entities_created == 0

    def test_builder_disabled_extraction(self, mock_settings_enabled, sample_chunks):
        """Test builder returns empty result when extraction disabled."""
        mock_settings_enabled.graph_entity_extraction_enabled = False

        builder = KnowledgeGraphBuilder()
        result = builder.build_from_chunks(sample_chunks)

        assert result.documents_created == 0

    def test_build_creates_document_node(
        self, mock_settings_enabled, mock_neo4j, mock_schema, mock_extractor, sample_chunks
    ):
        """Test building creates document nodes."""
        builder = KnowledgeGraphBuilder()
        result = builder.build_from_chunks(sample_chunks)

        assert result.documents_created == 1

    def test_build_creates_chunk_nodes(
        self, mock_settings_enabled, mock_neo4j, mock_schema, mock_extractor, sample_chunks
    ):
        """Test building creates chunk nodes."""
        builder = KnowledgeGraphBuilder()
        result = builder.build_from_chunks(sample_chunks)

        assert result.chunks_created == 2

    def test_build_deduplicates_documents(
        self, mock_settings_enabled, mock_neo4j, mock_schema, mock_extractor, sample_chunks
    ):
        """Test that documents with same doc_id are deduplicated."""
        builder = KnowledgeGraphBuilder()
        result = builder.build_from_chunks(sample_chunks)

        assert result.documents_created == 1

    def test_empty_chunks(self, mock_settings_enabled, mock_schema):
        """Test handling empty chunks list."""
        builder = KnowledgeGraphBuilder()
        result = builder.build_from_chunks([])

        assert result.documents_created == 0
        assert result.chunks_created == 0


class TestGraphBuildResult:
    """Test GraphBuildResult dataclass."""

    def test_default_values(self):
        """Test default values."""
        result = GraphBuildResult()
        assert result.documents_created == 0
        assert result.chunks_created == 0
        assert result.entities_created == 0
        assert result.entities_merged == 0
        assert result.mentions_created == 0
        assert result.errors == []

    def test_with_values(self):
        """Test with values."""
        result = GraphBuildResult(
            documents_created=5,
            chunks_created=100,
            entities_created=50,
            mentions_created=200,
            errors=["error1"],
        )
        assert result.documents_created == 5
        assert result.chunks_created == 100
        assert len(result.errors) == 1


class TestBuildGraphFromChunks:
    """Test build_graph_from_chunks convenience function."""

    def test_calls_builder(self):
        """Test that function calls builder correctly."""
        with patch("graph.graph_builder.get_settings") as mock_settings:
            settings = MagicMock()
            settings.neo4j_enabled = False
            mock_settings.return_value = settings

            result = build_graph_from_chunks([])
            assert isinstance(result, GraphBuildResult)
