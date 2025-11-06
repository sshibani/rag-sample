"""Delta-aware ingestion: compute changes between new and existing chunks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Set, Tuple

from data.chunkers import Chunk
from qdrant_client.http import models as rest
from utils.logging import get_logger

LOGGER = get_logger("delta")


@dataclass
class DeltaSummary:
    """Summary of delta operations for a single document."""

    doc_id: str
    file_name: str
    added: int
    updated: int
    deleted: int
    unchanged: int
    error: Optional[str] = None

    @property
    def changed(self) -> bool:
        """Returns True if any changes were made."""
        return self.added > 0 or self.updated > 0 or self.deleted > 0


@dataclass
class DeltaOperations:
    """Delta operations to perform on a document."""

    to_add: List[Chunk]  # Chunks to insert
    to_update: List[Chunk]  # Chunks with changed content
    to_delete: List[str]  # Point IDs to delete
    unchanged: List[str]  # Chunk IDs that haven't changed


def should_skip_file(file_hash: str, existing_points: List[rest.Record]) -> bool:
    """
    Check if file is unchanged based on hash comparison.

    Args:
        file_hash: SHA-256 hash of current file content
        existing_points: Existing points from Qdrant for this doc_id

    Returns:
        True if file hash matches and file can be skipped
    """
    if not existing_points:
        return False

    # Check chunk_id=0 (first chunk has file-level metadata)
    for point in existing_points:
        if point.payload and point.payload.get("chunk_id") == "0":
            existing_hash = point.payload.get("file_hash")
            if existing_hash == file_hash:
                LOGGER.debug("File hash unchanged, skipping re-ingestion")
                return True
            break

    return False


def compute_delta(
    doc_id: str,
    file_name: str,
    new_chunks: List[Chunk],
    existing_points: List[rest.Record],
    *,
    force_reembed: bool = False,
) -> Tuple[DeltaSummary, DeltaOperations]:
    """
    Compute delta between new chunks and existing points.

    Args:
        doc_id: Document ID
        file_name: File name for reporting
        new_chunks: Chunks from current chunking
        existing_points: Existing points from Qdrant
        force_reembed: If True, treat all chunks as updated (re-embed)

    Returns:
        Tuple of (DeltaSummary, DeltaOperations)

    Algorithm:
        1. Build maps of chunk_id -> chunk/point
        2. Compute set operations (new - existing, existing - new, intersection)
        3. For intersection, compare chunk_hash to detect updates
        4. Return operations and summary
    """
    # Build lookup maps
    new_map: Dict[str, Chunk] = {}
    for chunk in new_chunks:
        chunk_id = chunk.metadata.get("chunk_id", "")
        new_map[chunk_id] = chunk

    existing_map: Dict[str, rest.Record] = {}
    for point in existing_points:
        if point.payload:
            chunk_id = point.payload.get("chunk_id", "")
            existing_map[chunk_id] = point

    # Compute set operations
    new_ids = set(new_map.keys())
    existing_ids = set(existing_map.keys())

    to_add_ids = new_ids - existing_ids
    to_delete_ids = existing_ids - new_ids
    intersection_ids = new_ids & existing_ids

    # Detect updates vs unchanged in intersection
    to_update_ids: Set[str] = set()
    unchanged_ids: Set[str] = set()

    if force_reembed:
        # Force all existing chunks to update
        to_update_ids = intersection_ids
    else:
        for chunk_id in intersection_ids:
            new_chunk = new_map[chunk_id]
            existing_point = existing_map[chunk_id]

            new_hash = new_chunk.metadata.get("chunk_hash")
            old_hash = existing_point.payload.get("chunk_hash") if existing_point.payload else None

            if new_hash != old_hash:
                to_update_ids.add(chunk_id)
            else:
                unchanged_ids.add(chunk_id)

    # Check for chunking parameter drift
    _check_chunking_params_drift(new_chunks, existing_points)

    # Build operations
    to_add = [new_map[cid] for cid in to_add_ids]
    to_update = [new_map[cid] for cid in to_update_ids]
    to_delete = [existing_map[cid].id for cid in to_delete_ids]

    operations = DeltaOperations(
        to_add=to_add,
        to_update=to_update,
        to_delete=to_delete,
        unchanged=list(unchanged_ids),
    )

    summary = DeltaSummary(
        doc_id=doc_id,
        file_name=file_name,
        added=len(to_add),
        updated=len(to_update),
        deleted=len(to_delete),
        unchanged=len(unchanged_ids),
    )

    LOGGER.debug(
        "Delta for doc_id=%s: +%d ~%d -%d =%d",
        doc_id,
        summary.added,
        summary.updated,
        summary.deleted,
        summary.unchanged,
    )

    return summary, operations


def _check_chunking_params_drift(new_chunks: List[Chunk], existing_points: List[rest.Record]) -> None:
    """
    Warn if chunking parameters changed between runs.

    Args:
        new_chunks: New chunks with current parameters
        existing_points: Existing points with stored parameters
    """
    if not new_chunks or not existing_points:
        return

    # Get current params from first new chunk
    new_chunk_size = new_chunks[0].metadata.get("chunk_size")
    new_chunk_overlap = new_chunks[0].metadata.get("chunk_overlap")

    # Get existing params from first existing point
    existing_point = existing_points[0]
    if not existing_point.payload:
        return

    old_chunk_size = existing_point.payload.get("chunk_size")
    old_chunk_overlap = existing_point.payload.get("chunk_overlap")

    # Warn if changed
    if old_chunk_size and new_chunk_size != old_chunk_size:
        LOGGER.warning(
            "Chunking parameter drift detected: chunk_size changed from %s to %s. "
            "This may cause unexpected add/delete operations.",
            old_chunk_size,
            new_chunk_size,
        )

    if old_chunk_overlap and new_chunk_overlap != old_chunk_overlap:
        LOGGER.warning(
            "Chunking parameter drift detected: chunk_overlap changed from %s to %s. "
            "This may cause unexpected add/delete operations.",
            old_chunk_overlap,
            new_chunk_overlap,
        )


__all__ = ["DeltaSummary", "DeltaOperations", "should_skip_file", "compute_delta"]
