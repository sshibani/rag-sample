"""Document chunking with content hashing and stable IDs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Dict, List, Sequence

from config.settings import get_settings
from data.loaders import Document
from utils.hashing import compute_chunk_hash
from utils.ids import deterministic_id
from utils.logging import get_logger

LOGGER = get_logger("chunkers")


@dataclass
class Chunk:
    """Text chunk with metadata and stable ID."""

    id: str  # Qdrant point_id (deterministic UUID v5)
    text: str
    metadata: Dict[str, str | int | float] = field(default_factory=dict)


def generate_chunk_id(doc_id: str, chunk_idx: int) -> str:
    """
    Generate stable chunk ID from doc_id and chunk index.

    Returns a deterministic UUID v5 that is valid for Qdrant.
    Same doc_id and chunk_idx always produce the same UUID.

    Args:
        doc_id: Document ID (e.g., "doc:a7f3e9...")
        chunk_idx: Sequential chunk index (0, 1, 2, ...)

    Returns:
        UUID string suitable for Qdrant point_id
    """
    from utils.ids import deterministic_id

    return deterministic_id([doc_id, str(chunk_idx)])


def recursive_character_split(
    text: str,
    *,
    chunk_size: int,
    chunk_overlap: int,
) -> List[str]:
    """
    Split text into chunks using recursive character splitting.

    Tries to split on natural boundaries (paragraphs, sentences, words)
    before falling back to character splitting.

    Args:
        text: Text to split
        chunk_size: Target chunk size in characters
        chunk_overlap: Number of overlapping characters between chunks

    Returns:
        List of text chunks
    """
    if len(text) <= chunk_size:
        return [text]

    chunks: List[str] = []
    separators = ["\n\n", "\n", ". ", " ", ""]

    def split_with_separator(text: str, separator: str) -> List[str]:
        """Split text using the given separator."""
        if not separator:
            # Character-level split
            return list(text)
        return text.split(separator)

    def merge_splits(splits: List[str], separator: str) -> List[str]:
        """Merge splits into chunks of appropriate size."""
        result_chunks: List[str] = []
        current_chunk: List[str] = []
        current_length = 0

        for split in splits:
            split_length = len(split)

            # If adding this split would exceed chunk_size and we have content, finalize chunk
            if current_length + split_length > chunk_size and current_chunk:
                # Join and add to results
                chunk_text = separator.join(current_chunk)
                result_chunks.append(chunk_text)

                # Start new chunk with overlap
                # Calculate how many splits to keep for overlap
                overlap_length = 0
                overlap_splits: List[str] = []
                for i in range(len(current_chunk) - 1, -1, -1):
                    overlap_length += len(current_chunk[i]) + len(separator)
                    if overlap_length <= chunk_overlap:
                        overlap_splits.insert(0, current_chunk[i])
                    else:
                        break

                current_chunk = overlap_splits
                current_length = sum(len(s) for s in overlap_splits) + len(separator) * max(
                    0, len(overlap_splits) - 1
                )

            current_chunk.append(split)
            current_length += split_length + len(separator)

        # Add remaining chunk
        if current_chunk:
            result_chunks.append(separator.join(current_chunk))

        return result_chunks

    # Try each separator in order
    for separator in separators:
        splits = split_with_separator(text, separator)

        # Check if splits are small enough
        if all(len(split) <= chunk_size for split in splits):
            return merge_splits(splits, separator)

    # Fallback: character-level split
    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        chunks.append(chunk)
        start = end - chunk_overlap

    return chunks


def chunk_document(
    doc: Document,
    *,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> List[Chunk]:
    """
    Chunk a document into smaller pieces with metadata.

    Each chunk gets:
    - Stable ID: {doc_id}:{chunk_idx}
    - Content hash: SHA-256 of chunk text
    - Metadata: doc_id, chunk_id, file metadata, chunk parameters

    Args:
        doc: Document to chunk
        chunk_size: Target chunk size (None = use settings)
        chunk_overlap: Chunk overlap (None = use settings)

    Returns:
        List of Chunk objects
    """
    settings = get_settings()
    chunk_size = chunk_size or settings.chunk_size
    chunk_overlap = chunk_overlap or settings.chunk_overlap

    # Split text into chunks
    text_chunks = recursive_character_split(
        doc.content,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )

    # Build Chunk objects with metadata
    chunks: List[Chunk] = []
    ingest_time = datetime.now(timezone.utc).isoformat()

    for idx, text in enumerate(text_chunks):
        chunk_id_str = generate_chunk_id(doc.id, idx)
        chunk_hash = compute_chunk_hash(text)

        # Build metadata
        metadata: Dict[str, str | int | float] = {
            "doc_id": doc.id,
            "chunk_id": str(idx),  # Store as string for Qdrant compatibility
            "chunk_hash": chunk_hash,
            "chunk_size": chunk_size,
            "chunk_overlap": chunk_overlap,
            "ingest_time": ingest_time,
        }

        # Copy document metadata (except content)
        for key, value in doc.metadata.items():
            if key not in metadata:
                metadata[key] = value

        chunks.append(
            Chunk(
                id=chunk_id_str,
                text=text,
                metadata=metadata,
            )
        )

    LOGGER.debug("Chunked doc_id=%s into %d chunks", doc.id, len(chunks))
    return chunks


def chunk_documents(
    documents: Sequence[Document],
    *,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> List[Chunk]:
    """
    Chunk multiple documents.

    Args:
        documents: Sequence of documents to chunk
        chunk_size: Target chunk size (None = use settings)
        chunk_overlap: Chunk overlap (None = use settings)

    Returns:
        List of all chunks from all documents
    """
    all_chunks: List[Chunk] = []

    for doc in documents:
        chunks = chunk_document(doc, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        all_chunks.extend(chunks)

    LOGGER.info("Chunked %d documents into %d chunks", len(documents), len(all_chunks))
    return all_chunks


__all__ = ["Chunk", "generate_chunk_id", "chunk_document", "chunk_documents"]
