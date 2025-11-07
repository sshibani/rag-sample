"""Document loaders with deterministic ID generation and content hashing."""

from __future__ import annotations

import glob
import hashlib
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Sequence

from utils.hashing import compute_file_hash
from utils.ids import deterministic_id
from utils.logging import get_logger

LOGGER = get_logger("loaders")


@dataclass
class Document:
    """Document with content, metadata, and deterministic ID."""

    id: str
    content: str
    metadata: Dict[str, str | int | float] = field(default_factory=dict)


def generate_doc_id(file_path: str) -> str:
    """
    Generate deterministic doc_id from file path.

    Uses normalized relative path as the stable identifier.
    Format: doc:<sha256_hash>

    Args:
        file_path: File path (can be absolute or relative)

    Returns:
        Deterministic document ID (e.g., "doc:a7f3e9...")
    """
    # Normalize path (resolve relative paths, remove .. and .)
    normalized_path = str(Path(file_path).resolve())

    # Hash the normalized path
    path_hash = hashlib.sha256(normalized_path.encode("utf-8")).hexdigest()[:16]

    return f"doc:{path_hash}"


def document_from_text(
    name: str,
    text: str,
    *,
    extra_metadata: Dict[str, str | int | float] | None = None,
) -> Document:
    """
    Create a Document from text content with metadata.

    Generates deterministic doc_id from name and computes file_hash.

    Args:
        name: Document name (typically filename)
        text: Document content
        extra_metadata: Additional metadata fields

    Returns:
        Document with id, content, and metadata
    """
    doc_id = generate_doc_id(name)
    file_hash = compute_file_hash(text)

    metadata: Dict[str, str | int | float] = {
        "doc_id": doc_id,
        "file_name": name,
        "source": name,
        "file_hash": file_hash,
        "file_mtime": datetime.now(timezone.utc).isoformat(),
    }

    if extra_metadata:
        metadata.update(extra_metadata)

    return Document(id=doc_id, content=text, metadata=metadata)


def load_document_from_path(file_path: str) -> Document:
    """
    Load a document from a file path.

    Args:
        file_path: Path to the file

    Returns:
        Document with content and metadata

    Raises:
        FileNotFoundError: If file doesn't exist
        UnicodeDecodeError: If file isn't valid UTF-8
    """
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    # Read file content
    content = path.read_text(encoding="utf-8")

    # Get file metadata
    stat = path.stat()
    file_mtime = datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat()

    # Generate doc_id and file_hash
    doc_id = generate_doc_id(str(path))
    file_hash = compute_file_hash(content)

    metadata: Dict[str, str | int | float] = {
        "doc_id": doc_id,
        "file_name": path.name,
        "file_path": str(path),
        "source": str(path),
        "file_hash": file_hash,
        "file_mtime": file_mtime,
        "file_size": stat.st_size,
    }

    LOGGER.debug("Loaded document: %s (doc_id=%s, size=%d bytes)", path.name, doc_id, stat.st_size)

    return Document(id=doc_id, content=content, metadata=metadata)


def load_documents(paths: Sequence[str]) -> List[Document]:
    """
    Load documents from glob patterns or explicit paths.

    Args:
        paths: Sequence of glob patterns or file paths

    Returns:
        List of Document objects

    Examples:
        >>> load_documents(["docs/*.md"])
        >>> load_documents(["file1.txt", "file2.txt"])
    """
    documents: List[Document] = []
    seen_paths: set[str] = set()

    for pattern in paths:
        # Expand glob pattern
        matched_paths = glob.glob(pattern, recursive=True)

        if not matched_paths:
            # Not a glob, treat as explicit path
            matched_paths = [pattern]

        for file_path in matched_paths:
            path = Path(file_path)

            # Skip directories
            if path.is_dir():
                continue

            # Skip duplicates
            resolved_path = str(path.resolve())
            if resolved_path in seen_paths:
                continue

            seen_paths.add(resolved_path)

            # Load document
            try:
                doc = load_document_from_path(str(path))
                documents.append(doc)
            except Exception as exc:
                LOGGER.warning("Failed to load %s: %s", file_path, exc)

    LOGGER.info("Loaded %d documents from %d patterns", len(documents), len(paths))
    return documents


__all__ = ["Document", "generate_doc_id", "document_from_text", "load_document_from_path", "load_documents"]
