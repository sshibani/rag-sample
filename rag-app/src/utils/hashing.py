"""Content hashing utilities for delta-aware ingestion."""

from __future__ import annotations

import hashlib


def compute_file_hash(content: str) -> str:
    """
    Compute SHA-256 hash of normalized file content.

    Args:
        content: Raw file content text

    Returns:
        Hex-encoded SHA-256 hash string (64 characters)

    Example:
        >>> compute_file_hash("Hello World\\n")
        'a591a6d40bf420404a011733cfb7b190d62c65bf0bcda32b57b277d9ad9f146e'
    """
    normalized = content.strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def compute_chunk_hash(chunk_text: str) -> str:
    """
    Compute SHA-256 hash of chunk text.

    Args:
        chunk_text: Text content of a single chunk

    Returns:
        Hex-encoded SHA-256 hash string (64 characters)

    Note:
        Unlike file_hash, chunk text is NOT normalized (no strip)
        to preserve exact chunking boundaries for delta detection.
    """
    return hashlib.sha256(chunk_text.encode("utf-8")).hexdigest()


__all__ = ["compute_file_hash", "compute_chunk_hash"]
