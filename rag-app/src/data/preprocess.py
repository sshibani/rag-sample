"""Document preprocessing and cleaning."""

from __future__ import annotations

import re
from typing import List, Sequence

from data.loaders import Document
from utils.logging import get_logger

LOGGER = get_logger("preprocess")


def clean_text(text: str) -> str:
    """
    Clean and normalize text.

    Operations:
    - Remove excessive whitespace
    - Normalize line endings
    - Remove control characters
    - Strip leading/trailing whitespace

    Args:
        text: Raw text to clean

    Returns:
        Cleaned text
    """
    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")

    # Remove control characters (except newline and tab)
    text = re.sub(r"[\x00-\x08\x0B-\x0C\x0E-\x1F\x7F]", "", text)

    # Replace multiple spaces with single space
    text = re.sub(r" +", " ", text)

    # Replace multiple newlines with at most two newlines
    text = re.sub(r"\n{3,}", "\n\n", text)

    # Strip leading/trailing whitespace
    text = text.strip()

    return text


def clean_document(doc: Document) -> Document:
    """
    Clean a document's content.

    Args:
        doc: Document to clean

    Returns:
        New Document with cleaned content
    """
    cleaned_content = clean_text(doc.content)

    return Document(
        id=doc.id,
        content=cleaned_content,
        metadata=doc.metadata,
    )


def clean_documents(documents: Sequence[Document]) -> List[Document]:
    """
    Clean multiple documents.

    Args:
        documents: Sequence of documents to clean

    Returns:
        List of cleaned documents
    """
    cleaned_docs = [clean_document(doc) for doc in documents]
    LOGGER.debug("Cleaned %d documents", len(cleaned_docs))
    return cleaned_docs


__all__ = ["clean_text", "clean_document", "clean_documents"]
