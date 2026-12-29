"""Tests for graph-based retrieval."""

import pytest
from unittest.mock import patch, MagicMock

from retrieval.graph_retriever import GraphRetriever, RetrievedChunk, get_graph_retriever


class TestRetrievedChunk:
    """Test RetrievedChunk class."""

    def test_create_chunk(self):
        """Test creating a RetrievedChunk."""
        chunk = RetrievedChunk(
            id="uuid-123",
            text="Test text",
            score=0.85,
            metadata={"doc_id": "doc:abc", "graph_depth": 1},
        )
        assert chunk.id == "uuid-123"
        assert chunk.text == "Test text"
        assert chunk.score == 0.85
        assert chunk.metadata["doc_id"] == "doc:abc"

    def test_to_dict(self):
        """Test converting chunk to dictionary."""
        chunk = RetrievedChunk(
            id="uuid-123",
            text="Test text",
            score=0.85,
            metadata={"key": "value"},
        )
        result = chunk.to_dict()
        assert result["id"] == "uuid-123"
        assert result["text"] == "Test text"
        assert result["score"] == 0.85
        assert result["metadata"]["key"] == "value"

    def test_default_metadata(self):
        """Test default empty metadata."""
        chunk = RetrievedChunk(id="uuid", text="text", score=0.5)
        assert chunk.metadata == {}


class TestGraphRetriever:
    """Test GraphRetriever class."""

    @pytest.fixture
    def mock_settings_enabled(self):
        """Mock settings with graph retrieval enabled."""
        with patch("retrieval.graph_retriever.get_settings") as mock:
            settings = MagicMock()
            settings.neo4j_enabled = True
            settings.graph_retrieval_enabled = True
            settings.graph_traversal_depth = 1
            settings.graph_max_entities = 10
            settings.graph_retrieval_top_k = 20
            settings.graph_entity_types = "PERSON,ORG,GPE"
            mock.return_value = settings
            yield settings

    @pytest.fixture
    def mock_settings_disabled(self):
        """Mock settings with Neo4j disabled."""
        with patch("retrieval.graph_retriever.get_settings") as mock:
            settings = MagicMock()
            settings.neo4j_enabled = False
            settings.graph_retrieval_enabled = False
            settings.graph_traversal_depth = 1
            settings.graph_max_entities = 10
            settings.graph_retrieval_top_k = 20
            settings.graph_entity_types = "PERSON,ORG,GPE"
            mock.return_value = settings
            yield settings

    @pytest.fixture
    def mock_entity_extractor(self):
        """Mock entity extractor."""
        with patch("retrieval.graph_retriever.GraphEntityExtractor") as mock:
            extractor = MagicMock()
            mock.return_value = extractor
            yield extractor

    @pytest.fixture
    def mock_neo4j(self):
        """Mock Neo4j execute_query."""
        with patch("retrieval.graph_retriever.execute_query") as mock:
            yield mock

    def test_init_default_settings(self, mock_settings_enabled, mock_entity_extractor):
        """Test initialization with default settings."""
        retriever = GraphRetriever()
        assert retriever.max_depth == 1
        assert retriever.max_entities == 10
        assert "PERSON" in retriever.entity_types

    def test_init_custom_params(self, mock_settings_enabled, mock_entity_extractor):
        """Test initialization with custom parameters."""
        retriever = GraphRetriever(
            max_depth=2,
            max_entities=5,
            entity_types={"PERSON", "ORG"},
        )
        assert retriever.max_depth == 2
        assert retriever.max_entities == 5
        assert retriever.entity_types == {"PERSON", "ORG"}

    def test_extract_query_entities(self, mock_settings_enabled, mock_entity_extractor):
        """Test entity extraction from query."""
        mock_entity_extractor.extract_from_text.return_value = [
            MagicMock(normalized_name="steve jobs"),
            MagicMock(normalized_name="apple"),
        ]

        retriever = GraphRetriever()
        entities = retriever.extract_query_entities("Who founded Apple?")

        mock_entity_extractor.extract_from_text.assert_called_once_with("Who founded Apple?")
        assert entities == ["steve jobs", "apple"]

    def test_extract_query_entities_truncation(self, mock_settings_enabled, mock_entity_extractor):
        """Test entity extraction truncates to max_entities."""
        mock_entity_extractor.extract_from_text.return_value = [
            MagicMock(normalized_name=f"entity{i}") for i in range(15)
        ]

        retriever = GraphRetriever(max_entities=5)
        entities = retriever.extract_query_entities("Query with many entities")

        assert len(entities) == 5

    def test_retrieve_disabled(self, mock_settings_disabled, mock_entity_extractor):
        """Test retrieve returns empty when disabled."""
        retriever = GraphRetriever()
        result = retriever.retrieve("Test query")
        assert result == []

    def test_retrieve_no_entities(self, mock_settings_enabled, mock_entity_extractor):
        """Test retrieve returns empty when no entities found."""
        mock_entity_extractor.extract_from_text.return_value = []

        retriever = GraphRetriever()
        result = retriever.retrieve("The sky is blue")
        assert result == []

    def test_retrieve_by_entities_empty(self, mock_settings_enabled, mock_entity_extractor):
        """Test retrieve_by_entities with empty list."""
        retriever = GraphRetriever()
        result = retriever.retrieve_by_entities([])
        assert result == []

    def test_retrieve_by_entities_success(
        self, mock_settings_enabled, mock_entity_extractor, mock_neo4j
    ):
        """Test successful entity-based retrieval."""
        mock_neo4j.return_value = [
            {
                "id": "uuid-1",
                "text": "Apple was founded by Steve Jobs.",
                "doc_id": "doc:abc",
                "chunk_id": 0,
                "matched_entities": ["steve jobs", "apple"],
                "total_mentions": 5,
                "entity_count": 2,
                "entity_coverage": 1.0,
                "mention_score": 0.5,
            },
            {
                "id": "uuid-2",
                "text": "Steve Jobs was a visionary.",
                "doc_id": "doc:def",
                "chunk_id": 0,
                "matched_entities": ["steve jobs"],
                "total_mentions": 2,
                "entity_count": 1,
                "entity_coverage": 0.5,
                "mention_score": 0.8,
            },
        ]

        retriever = GraphRetriever()
        result = retriever.retrieve_by_entities(["steve jobs", "apple"], limit=10)

        assert len(result) == 2
        assert result[0].id == "uuid-1"
        assert result[0].metadata["graph_depth"] == 1
        assert result[0].metadata["retrieval_source"] == "graph"
        assert "steve jobs" in result[0].metadata["graph_entities"]

    def test_retrieve_by_entities_neo4j_disabled(
        self, mock_settings_disabled, mock_entity_extractor
    ):
        """Test retrieve_by_entities when Neo4j disabled."""
        retriever = GraphRetriever()
        result = retriever.retrieve_by_entities(["steve jobs"])
        assert result == []

    def test_retrieve_by_entities_connection_error(
        self, mock_settings_enabled, mock_entity_extractor, mock_neo4j
    ):
        """Test graceful handling of connection errors."""
        from graph.errors import GraphConnectionError

        mock_neo4j.side_effect = GraphConnectionError("Connection failed")

        retriever = GraphRetriever()
        result = retriever.retrieve_by_entities(["steve jobs"])
        assert result == []

    def test_retrieve_by_entities_query_error(
        self, mock_settings_enabled, mock_entity_extractor, mock_neo4j
    ):
        """Test graceful handling of query errors."""
        from graph.errors import GraphQueryError

        mock_neo4j.side_effect = GraphQueryError("Query failed")

        retriever = GraphRetriever()
        result = retriever.retrieve_by_entities(["steve jobs"])
        assert result == []

    def test_retrieve_full_flow(
        self, mock_settings_enabled, mock_entity_extractor, mock_neo4j
    ):
        """Test full retrieve flow: extract entities → query graph → return chunks."""
        mock_entity_extractor.extract_from_text.return_value = [
            MagicMock(normalized_name="google"),
        ]
        mock_neo4j.return_value = [
            {
                "id": "uuid-1",
                "text": "Google is headquartered in Mountain View.",
                "doc_id": "doc:123",
                "chunk_id": 0,
                "matched_entities": ["google"],
                "total_mentions": 3,
                "entity_count": 1,
                "entity_coverage": 1.0,
                "mention_score": 0.6,
            }
        ]

        retriever = GraphRetriever()
        result = retriever.retrieve("Where is Google located?")

        assert len(result) == 1
        assert result[0].id == "uuid-1"
        mock_entity_extractor.extract_from_text.assert_called_once()
        mock_neo4j.assert_called_once()

    def test_retrieve_with_expansion(
        self, mock_settings_enabled, mock_entity_extractor, mock_neo4j
    ):
        """Test multi-hop retrieval with expansion."""
        mock_neo4j.return_value = [
            {
                "id": "uuid-1",
                "text": "Direct mention",
                "doc_id": "doc:1",
                "chunk_id": 0,
                "matched_entities": ["entity1"],
                "total_mentions": 5,
                "graph_depth": 1,
            },
            {
                "id": "uuid-2",
                "text": "Expanded mention",
                "doc_id": "doc:2",
                "chunk_id": 0,
                "matched_entities": ["entity2"],
                "total_mentions": 2,
                "graph_depth": 2,
            },
        ]

        retriever = GraphRetriever(max_depth=2)
        result = retriever.retrieve_by_entities(["entity1"], limit=10, depth=2)

        assert len(result) == 2
        # First result should have higher score (depth 1)
        assert result[0].metadata["graph_depth"] == 1
        assert result[1].metadata["graph_depth"] == 2


class TestGetGraphRetriever:
    """Test factory function."""

    def test_get_graph_retriever(self):
        """Test factory creates retriever with settings."""
        with patch("retrieval.graph_retriever.get_settings") as mock_settings:
            settings = MagicMock()
            settings.graph_traversal_depth = 2
            settings.graph_max_entities = 15
            settings.graph_entity_types = "PERSON,ORG"
            settings.neo4j_enabled = True
            settings.graph_retrieval_enabled = True
            mock_settings.return_value = settings

            with patch("retrieval.graph_retriever.GraphEntityExtractor"):
                retriever = get_graph_retriever()

            assert retriever.max_depth == 2
            assert retriever.max_entities == 15


class TestGraphRetrieverScoring:
    """Test scoring logic."""

    @pytest.fixture
    def mock_settings(self):
        """Mock settings for scoring tests."""
        with patch("retrieval.graph_retriever.get_settings") as mock:
            settings = MagicMock()
            settings.neo4j_enabled = True
            settings.graph_retrieval_enabled = True
            settings.graph_traversal_depth = 1
            settings.graph_max_entities = 10
            settings.graph_retrieval_top_k = 20
            settings.graph_entity_types = "PERSON,ORG"
            mock.return_value = settings
            yield settings

    @pytest.fixture
    def mock_extractor(self):
        """Mock extractor for scoring tests."""
        with patch("retrieval.graph_retriever.GraphEntityExtractor") as mock:
            yield mock.return_value

    def test_scoring_entity_coverage(self, mock_settings, mock_extractor):
        """Test that entity coverage affects score."""
        with patch("retrieval.graph_retriever.execute_query") as mock_neo4j:
            # High coverage chunk
            mock_neo4j.return_value = [
                {
                    "id": "uuid-high",
                    "text": "High coverage",
                    "doc_id": "doc:1",
                    "chunk_id": 0,
                    "matched_entities": ["e1", "e2"],
                    "total_mentions": 2,
                    "entity_count": 2,
                    "entity_coverage": 1.0,  # All query entities matched
                    "mention_score": 0.5,
                },
                {
                    "id": "uuid-low",
                    "text": "Low coverage",
                    "doc_id": "doc:2",
                    "chunk_id": 0,
                    "matched_entities": ["e1"],
                    "total_mentions": 1,
                    "entity_count": 1,
                    "entity_coverage": 0.5,  # Half of query entities matched
                    "mention_score": 0.5,
                },
            ]

            retriever = GraphRetriever()
            result = retriever.retrieve_by_entities(["e1", "e2"], limit=10)

            # Higher coverage should result in higher score
            assert result[0].score > result[1].score

    def test_scoring_depth_penalty(self, mock_settings, mock_extractor):
        """Test that deeper results have lower scores."""
        with patch("retrieval.graph_retriever.execute_query") as mock_neo4j:
            mock_neo4j.return_value = [
                {
                    "id": "uuid-depth1",
                    "text": "Depth 1",
                    "doc_id": "doc:1",
                    "chunk_id": 0,
                    "matched_entities": ["e1"],
                    "total_mentions": 2,
                    "graph_depth": 1,
                },
                {
                    "id": "uuid-depth2",
                    "text": "Depth 2",
                    "doc_id": "doc:2",
                    "chunk_id": 0,
                    "matched_entities": ["e2"],
                    "total_mentions": 2,
                    "graph_depth": 2,
                },
            ]

            retriever = GraphRetriever(max_depth=2)
            result = retriever.retrieve_by_entities(["e1"], limit=10, depth=2)

            # Depth 1 should have higher score than depth 2
            depth1_chunk = next(c for c in result if c.metadata["graph_depth"] == 1)
            depth2_chunk = next(c for c in result if c.metadata["graph_depth"] == 2)
            assert depth1_chunk.score > depth2_chunk.score
