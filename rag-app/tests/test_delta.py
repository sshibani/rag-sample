"""Tests for delta-aware ingestion."""

from __future__ import annotations

import pytest
from qdrant_client.http import models as rest

from data.chunkers import Chunk
from pipeline.delta import DeltaSummary, compute_delta, should_skip_file


def test_should_skip_file_when_hash_matches():
    """Test that file is skipped when hash matches existing."""
    file_hash = "abc123def456"
    existing_points = [
        rest.Record(
            id="doc:0",
            payload={
                "chunk_id": "0",
                "file_hash": "abc123def456",
                "text": "content",
            },
            vector=None,
        )
    ]

    result = should_skip_file(file_hash, existing_points)
    assert result is True


def test_should_skip_file_when_hash_differs():
    """Test that file is not skipped when hash differs."""
    file_hash = "new_hash_xyz"
    existing_points = [
        rest.Record(
            id="doc:0",
            payload={
                "chunk_id": "0",
                "file_hash": "old_hash_abc",
                "text": "content",
            },
            vector=None,
        )
    ]

    result = should_skip_file(file_hash, existing_points)
    assert result is False


def test_should_skip_file_when_no_existing_points():
    """Test that file is not skipped when no existing points."""
    file_hash = "abc123"
    existing_points = []

    result = should_skip_file(file_hash, existing_points)
    assert result is False


def test_compute_delta_all_new_chunks():
    """Test delta computation when all chunks are new."""
    new_chunks = [
        Chunk(
            id="doc:0",
            text="chunk 0",
            metadata={"doc_id": "doc123", "chunk_id": "0", "chunk_hash": "hash0"},
        ),
        Chunk(
            id="doc:1",
            text="chunk 1",
            metadata={"doc_id": "doc123", "chunk_id": "1", "chunk_hash": "hash1"},
        ),
    ]
    existing_points = []

    summary, operations = compute_delta("doc123", "test.txt", new_chunks, existing_points)

    assert summary.added == 2
    assert summary.updated == 0
    assert summary.deleted == 0
    assert summary.unchanged == 0
    assert len(operations.to_add) == 2
    assert len(operations.to_update) == 0
    assert len(operations.to_delete) == 0


def test_compute_delta_all_unchanged():
    """Test delta computation when all chunks unchanged."""
    new_chunks = [
        Chunk(
            id="doc:0",
            text="chunk 0",
            metadata={"doc_id": "doc123", "chunk_id": "0", "chunk_hash": "hash0"},
        ),
    ]
    existing_points = [
        rest.Record(
            id="doc:0",
            payload={"doc_id": "doc123", "chunk_id": "0", "chunk_hash": "hash0", "text": "chunk 0"},
            vector=None,
        )
    ]

    summary, operations = compute_delta("doc123", "test.txt", new_chunks, existing_points)

    assert summary.added == 0
    assert summary.updated == 0
    assert summary.deleted == 0
    assert summary.unchanged == 1
    assert len(operations.to_add) == 0
    assert len(operations.to_update) == 0
    assert len(operations.to_delete) == 0


def test_compute_delta_mixed_operations():
    """Test delta computation with add, update, delete operations."""
    new_chunks = [
        # Unchanged chunk
        Chunk(
            id="doc:0",
            text="chunk 0",
            metadata={"doc_id": "doc123", "chunk_id": "0", "chunk_hash": "hash0"},
        ),
        # Updated chunk (hash changed)
        Chunk(
            id="doc:1",
            text="chunk 1 updated",
            metadata={"doc_id": "doc123", "chunk_id": "1", "chunk_hash": "hash1_new"},
        ),
        # New chunk
        Chunk(
            id="doc:3",
            text="chunk 3 new",
            metadata={"doc_id": "doc123", "chunk_id": "3", "chunk_hash": "hash3"},
        ),
    ]

    existing_points = [
        rest.Record(
            id="doc:0",
            payload={"chunk_id": "0", "chunk_hash": "hash0", "text": "chunk 0"},
            vector=None,
        ),
        rest.Record(
            id="doc:1",
            payload={"chunk_id": "1", "chunk_hash": "hash1_old", "text": "chunk 1 old"},
            vector=None,
        ),
        rest.Record(
            id="doc:2",
            payload={"chunk_id": "2", "chunk_hash": "hash2", "text": "chunk 2 deleted"},
            vector=None,
        ),
    ]

    summary, operations = compute_delta("doc123", "test.txt", new_chunks, existing_points)

    assert summary.added == 1  # chunk 3
    assert summary.updated == 1  # chunk 1
    assert summary.deleted == 1  # chunk 2
    assert summary.unchanged == 1  # chunk 0

    assert len(operations.to_add) == 1
    assert operations.to_add[0].metadata["chunk_id"] == "3"

    assert len(operations.to_update) == 1
    assert operations.to_update[0].metadata["chunk_id"] == "1"

    assert len(operations.to_delete) == 1
    assert operations.to_delete[0] == "doc:2"


def test_compute_delta_force_reembed():
    """Test that force_reembed treats all existing chunks as updated."""
    new_chunks = [
        Chunk(
            id="doc:0",
            text="chunk 0",
            metadata={"doc_id": "doc123", "chunk_id": "0", "chunk_hash": "hash0"},
        ),
        Chunk(
            id="doc:1",
            text="chunk 1",
            metadata={"doc_id": "doc123", "chunk_id": "1", "chunk_hash": "hash1"},
        ),
    ]

    existing_points = [
        rest.Record(
            id="doc:0",
            payload={"chunk_id": "0", "chunk_hash": "hash0", "text": "chunk 0"},
            vector=None,
        ),
        rest.Record(
            id="doc:1",
            payload={"chunk_id": "1", "chunk_hash": "hash1", "text": "chunk 1"},
            vector=None,
        ),
    ]

    summary, operations = compute_delta(
        "doc123", "test.txt", new_chunks, existing_points, force_reembed=True
    )

    assert summary.added == 0
    assert summary.updated == 2  # All existing chunks treated as updated
    assert summary.deleted == 0
    assert summary.unchanged == 0

    assert len(operations.to_add) == 0
    assert len(operations.to_update) == 2
    assert len(operations.to_delete) == 0


def test_compute_delta_with_deletions_only():
    """Test delta when document shrunk (only deletions)."""
    new_chunks = []

    existing_points = [
        rest.Record(
            id="doc:0",
            payload={"chunk_id": "0", "chunk_hash": "hash0", "text": "chunk 0"},
            vector=None,
        ),
        rest.Record(
            id="doc:1",
            payload={"chunk_id": "1", "chunk_hash": "hash1", "text": "chunk 1"},
            vector=None,
        ),
    ]

    summary, operations = compute_delta("doc123", "test.txt", new_chunks, existing_points)

    assert summary.added == 0
    assert summary.updated == 0
    assert summary.deleted == 2
    assert summary.unchanged == 0

    assert len(operations.to_delete) == 2


def test_delta_summary_changed_property():
    """Test DeltaSummary.changed property."""
    # No changes
    summary = DeltaSummary(
        doc_id="doc1", file_name="test.txt", added=0, updated=0, deleted=0, unchanged=5
    )
    assert summary.changed is False

    # Has additions
    summary = DeltaSummary(
        doc_id="doc1", file_name="test.txt", added=1, updated=0, deleted=0, unchanged=5
    )
    assert summary.changed is True

    # Has updates
    summary = DeltaSummary(
        doc_id="doc1", file_name="test.txt", added=0, updated=1, deleted=0, unchanged=5
    )
    assert summary.changed is True

    # Has deletions
    summary = DeltaSummary(
        doc_id="doc1", file_name="test.txt", added=0, updated=0, deleted=1, unchanged=5
    )
    assert summary.changed is True
