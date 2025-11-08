"""Tests for ID generation utilities."""

from __future__ import annotations

from utils.ids import uuid4, deterministic_id


def test_uuid4() -> None:
    """Test UUID4 generation."""
    # Generate multiple UUIDs
    id1 = uuid4()
    id2 = uuid4()

    # Should return strings
    assert isinstance(id1, str)
    assert isinstance(id2, str)

    # Should be valid UUID format (36 characters with dashes)
    assert len(id1) == 36
    assert len(id2) == 36
    assert id1.count("-") == 4
    assert id2.count("-") == 4

    # Should be random (different each time)
    assert id1 != id2


def test_deterministic_id() -> None:
    """Test deterministic ID generation."""
    # Same input should produce same output
    id1 = deterministic_id(["doc", "123"])
    id2 = deterministic_id(["doc", "123"])
    assert id1 == id2

    # Should return valid UUID format
    assert isinstance(id1, str)
    assert len(id1) == 36
    assert id1.count("-") == 4

    # Different input should produce different output
    id3 = deterministic_id(["doc", "456"])
    assert id1 != id3

    # Different parts order matters
    id4 = deterministic_id(["123", "doc"])
    assert id1 != id4


def test_deterministic_id_with_multiple_parts() -> None:
    """Test deterministic ID with multiple parts."""
    id1 = deterministic_id(["part1", "part2", "part3"])
    id2 = deterministic_id(["part1", "part2", "part3"])
    assert id1 == id2

    # Different number of parts
    id3 = deterministic_id(["part1", "part2"])
    assert id1 != id3


def test_deterministic_id_with_special_chars() -> None:
    """Test deterministic ID generation with special characters."""
    id1 = deterministic_id(["/path/to/file.txt", "0"])
    id2 = deterministic_id(["/path/to/file.txt", "0"])
    assert id1 == id2

    # Different paths should produce different IDs
    id3 = deterministic_id(["/path/to/other.txt", "0"])
    assert id1 != id3


def test_deterministic_id_empty_parts() -> None:
    """Test deterministic ID with empty parts."""
    id1 = deterministic_id([])
    id2 = deterministic_id([])
    assert id1 == id2

    # Single empty string should still be deterministic
    id3 = deterministic_id([""])
    id4 = deterministic_id([""])
    assert id3 == id4
