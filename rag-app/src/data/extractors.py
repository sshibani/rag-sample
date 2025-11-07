"""Text extraction from various file formats (PDF, DOCX)."""

from __future__ import annotations

import io
from typing import Literal

from utils.logging import get_logger

LOGGER = get_logger("extractors")

FileType = Literal["text", "markdown", "pdf", "docx", "unknown"]


def detect_file_type(filename: str, content_type: str | None = None) -> FileType:
    """
    Detect file type from filename and content type.

    Args:
        filename: File name with extension
        content_type: MIME type (optional)

    Returns:
        File type: "text", "markdown", "pdf", "docx", or "unknown"
    """
    filename_lower = filename.lower()

    # Check file extension
    if filename_lower.endswith((".txt", ".log")):
        return "text"
    elif filename_lower.endswith((".md", ".markdown")):
        return "markdown"
    elif filename_lower.endswith(".pdf"):
        return "pdf"
    elif filename_lower.endswith((".docx", ".doc")):
        return "docx"

    # Check MIME type
    if content_type:
        if "text/plain" in content_type:
            return "text"
        elif "text/markdown" in content_type:
            return "markdown"
        elif "application/pdf" in content_type:
            return "pdf"
        elif "application/vnd.openxmlformats-officedocument.wordprocessingml" in content_type:
            return "docx"
        elif "application/msword" in content_type:
            return "docx"

    return "unknown"


def extract_text_from_pdf(content: bytes) -> str:
    """
    Extract text from PDF bytes.

    Args:
        content: PDF file bytes

    Returns:
        Extracted text

    Raises:
        ImportError: If pypdf is not installed
        Exception: If PDF parsing fails
    """
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise ImportError("pypdf is required for PDF extraction. Install with: pip install pypdf") from exc

    try:
        pdf_file = io.BytesIO(content)
        reader = PdfReader(pdf_file)

        text_parts: list[str] = []
        for page_num, page in enumerate(reader.pages, start=1):
            try:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
            except Exception as exc:
                LOGGER.warning("Failed to extract text from page %d: %s", page_num, exc)

        text = "\n\n".join(text_parts)
        LOGGER.debug("Extracted %d characters from PDF (%d pages)", len(text), len(reader.pages))
        return text

    except Exception as exc:
        LOGGER.error("Failed to parse PDF: %s", exc, exc_info=True)
        raise


def extract_text_from_docx(content: bytes) -> str:
    """
    Extract text from DOCX bytes.

    Args:
        content: DOCX file bytes

    Returns:
        Extracted text

    Raises:
        ImportError: If python-docx is not installed
        Exception: If DOCX parsing fails
    """
    try:
        from docx import Document
    except ImportError as exc:
        raise ImportError(
            "python-docx is required for DOCX extraction. Install with: pip install python-docx"
        ) from exc

    try:
        docx_file = io.BytesIO(content)
        doc = Document(docx_file)

        text_parts: list[str] = []

        # Extract paragraphs
        for para in doc.paragraphs:
            if para.text.strip():
                text_parts.append(para.text)

        # Extract tables
        for table in doc.tables:
            for row in table.rows:
                row_text = " | ".join(cell.text.strip() for cell in row.cells)
                if row_text.strip():
                    text_parts.append(row_text)

        text = "\n\n".join(text_parts)
        LOGGER.debug("Extracted %d characters from DOCX", len(text))
        return text

    except Exception as exc:
        LOGGER.error("Failed to parse DOCX: %s", exc, exc_info=True)
        raise


__all__ = ["FileType", "detect_file_type", "extract_text_from_pdf", "extract_text_from_docx"]
