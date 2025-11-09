"""Tests for data loaders and chunkers."""

from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from data.chunkers import chunk_document, chunk_documents, generate_chunk_id
from data.loaders import Document, document_from_text, generate_doc_id, load_document_from_path
from data.preprocess import clean_text


def test_generate_doc_id_deterministic():
    """Test that doc_id is deterministic for the same path."""
    doc_id_1 = generate_doc_id("path/to/file.txt")
    doc_id_2 = generate_doc_id("path/to/file.txt")

    assert doc_id_1 == doc_id_2
    assert doc_id_1.startswith("doc:")
    assert len(doc_id_1.split(":")[1]) == 16  # 16 char hash


def test_generate_doc_id_different_paths():
    """Test that different paths produce different doc_ids."""
    doc_id_1 = generate_doc_id("path/to/file1.txt")
    doc_id_2 = generate_doc_id("path/to/file2.txt")

    assert doc_id_1 != doc_id_2


def test_document_from_text():
    """Test creating a Document from text."""
    doc = document_from_text("test.txt", "Hello World!")

    assert doc.id.startswith("doc:")
    assert doc.content == "Hello World!"
    assert doc.metadata["file_name"] == "test.txt"
    assert doc.metadata["source"] == "test.txt"
    assert "file_hash" in doc.metadata
    assert "file_mtime" in doc.metadata
    assert "doc_id" in doc.metadata


def test_document_from_text_with_extra_metadata():
    """Test creating a Document with extra metadata."""
    doc = document_from_text(
        "test.txt",
        "Hello World!",
        extra_metadata={"custom_field": "custom_value"},
    )

    assert doc.metadata["custom_field"] == "custom_value"
    assert doc.metadata["file_name"] == "test.txt"


def test_load_document_from_path():
    """Test loading a document from a file path."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".txt", delete=False) as f:
        f.write("Test content\nLine 2\nLine 3")
        temp_path = f.name

    try:
        doc = load_document_from_path(temp_path)

        assert doc.id.startswith("doc:")
        assert doc.content == "Test content\nLine 2\nLine 3"
        assert doc.metadata["file_name"] == Path(temp_path).name
        assert "file_hash" in doc.metadata
        assert "file_mtime" in doc.metadata
        assert "file_size" in doc.metadata
        assert doc.metadata["file_size"] == 26  # Length of content
    finally:
        Path(temp_path).unlink()


def test_load_document_from_path_file_not_found():
    """Test loading from non-existent path raises FileNotFoundError."""
    with pytest.raises(FileNotFoundError):
        load_document_from_path("/nonexistent/path/file.txt")


def test_generate_chunk_id():
    """Test chunk ID generation - should produce deterministic UUIDs."""
    import uuid

    # Generate chunk IDs
    chunk_id_0 = generate_chunk_id("doc:abc123", 0)
    chunk_id_5 = generate_chunk_id("doc:abc123", 5)

    # Should be valid UUIDs
    assert uuid.UUID(chunk_id_0)
    assert uuid.UUID(chunk_id_5)

    # Should be deterministic (same input = same output)
    assert chunk_id_0 == generate_chunk_id("doc:abc123", 0)
    assert chunk_id_5 == generate_chunk_id("doc:abc123", 5)

    # Different inputs should produce different UUIDs
    assert chunk_id_0 != chunk_id_5


def test_chunk_document():
    """Test chunking a document."""
    import uuid

    doc = Document(
        id="doc:test123",
        content="This is a test document. " * 20,  # ~500 chars
        metadata={"file_name": "test.txt", "doc_id": "doc:test123"},
    )

    chunks = chunk_document(doc, chunk_size=100, chunk_overlap=20)

    assert len(chunks) > 1
    for i, chunk in enumerate(chunks):
        # Chunk ID should be a valid UUID
        assert uuid.UUID(chunk.id)
        # Chunk ID should be deterministic
        expected_id = generate_chunk_id("doc:test123", i)
        assert chunk.id == expected_id
        assert chunk.metadata["doc_id"] == "doc:test123"
        assert chunk.metadata["chunk_id"] == str(i)
        assert "chunk_hash" in chunk.metadata
        assert chunk.metadata["chunk_size"] == 100
        assert chunk.metadata["chunk_overlap"] == 20


def test_chunk_document_small_content():
    """Test chunking a document smaller than chunk_size."""
    doc = Document(
        id="doc:small",
        content="Small content",
        metadata={"file_name": "small.txt", "doc_id": "doc:small"},
    )

    chunks = chunk_document(doc, chunk_size=100, chunk_overlap=20)

    assert len(chunks) == 1
    assert chunks[0].text == "Small content"


def test_chunk_documents_multiple():
    """Test chunking multiple documents."""
    docs = [
        Document(
            id="doc:1",
            content="Document 1 content",
            metadata={"doc_id": "doc:1"},
        ),
        Document(
            id="doc:2",
            content="Document 2 content",
            metadata={"doc_id": "doc:2"},
        ),
    ]

    chunks = chunk_documents(docs, chunk_size=100, chunk_overlap=20)

    assert len(chunks) == 2
    assert chunks[0].metadata["doc_id"] == "doc:1"
    assert chunks[1].metadata["doc_id"] == "doc:2"


def test_clean_text():
    """Test text cleaning and normalization."""
    dirty_text = "  Hello   World  \n\n\n\nMultiple   spaces   "

    cleaned = clean_text(dirty_text)

    assert "Hello World" in cleaned
    assert "Multiple spaces" in cleaned
    # Check excessive whitespace is reduced
    assert "   " not in cleaned
    # Check excessive newlines are reduced
    assert "\n\n\n" not in cleaned


def test_clean_text_control_characters():
    """Test removal of control characters."""
    text_with_control = "Hello\x00World\x1FTest"

    cleaned = clean_text(text_with_control)

    assert cleaned == "HelloWorldTest"
    assert "\x00" not in cleaned
    assert "\x1F" not in cleaned


def test_chunk_document_metadata_inheritance():
    """Test that chunks inherit document metadata."""
    doc = Document(
        id="doc:test",
        content="Test content",
        metadata={
            "doc_id": "doc:test",
            "file_name": "test.txt",
            "custom_field": "custom_value",
        },
    )

    chunks = chunk_document(doc, chunk_size=100, chunk_overlap=20)

    assert len(chunks) == 1
    assert chunks[0].metadata["custom_field"] == "custom_value"
    assert chunks[0].metadata["file_name"] == "test.txt"
    assert chunks[0].metadata["doc_id"] == "doc:test"
