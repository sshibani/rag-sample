"""Tests for structure-aware document chunking."""

from __future__ import annotations

import pytest

from data.loaders import Document
from data.structure_chunkers import (
    chunk_document_structured,
    chunk_section_by_tokens,
    detect_doc_type,
    parse_html_structure,
    parse_markdown_structure,
)


class TestMarkdownParsing:
    """Test Markdown structure parsing."""

    def test_parse_simple_markdown(self):
        """Test parsing Markdown with simple headings."""
        content = """# Introduction

This is the introduction section.

## Background

Some background information.

## Methodology

The methodology section content.

# Conclusion

Final thoughts here.
"""
        sections = parse_markdown_structure(content)

        assert len(sections) > 0
        # Check that sections have heading paths
        assert all(s.heading_path for s in sections)
        assert all(s.text for s in sections)

    def test_parse_nested_markdown_headings(self):
        """Test parsing nested Markdown headings."""
        content = """# Chapter 1

Introduction to chapter 1.

## Section 1.1

Content of section 1.1.

### Subsection 1.1.1

Detailed content.

## Section 1.2

Content of section 1.2.

# Chapter 2

Second chapter content.
"""
        sections = parse_markdown_structure(content)

        assert len(sections) > 0
        # Verify heading hierarchy is captured
        paths = [s.heading_path for s in sections]
        # Should have nested paths like ['Chapter 1', 'Section 1.1', 'Subsection 1.1.1']
        assert any(len(path) >= 3 for path in paths)

    def test_parse_markdown_with_anchors(self):
        """Test parsing Markdown with anchors."""
        content = """# Overview {#overview}

This section has an anchor.

## Details {#details}

More details here.
"""
        sections = parse_markdown_structure(content)

        assert len(sections) > 0

    def test_parse_empty_markdown(self):
        """Test parsing empty Markdown."""
        sections = parse_markdown_structure("")
        assert len(sections) == 0

    def test_parse_markdown_no_headings(self):
        """Test parsing Markdown without headings."""
        content = "Just plain text without any headings."
        sections = parse_markdown_structure(content)
        # Should return the content as-is or empty list
        assert len(sections) >= 0


class TestHTMLParsing:
    """Test HTML structure parsing."""

    def test_parse_simple_html(self):
        """Test parsing HTML with simple headings."""
        content = """<html>
<body>
<h1>Introduction</h1>
<p>This is the introduction.</p>

<h2>Background</h2>
<p>Background information.</p>

<h2>Methodology</h2>
<p>Methodology content.</p>

<h1>Conclusion</h1>
<p>Final thoughts.</p>
</body>
</html>"""
        sections = parse_html_structure(content)

        assert len(sections) > 0
        assert all(s.heading_path for s in sections)
        assert all(s.text.strip() for s in sections)

    def test_parse_nested_html_headings(self):
        """Test parsing nested HTML headings."""
        content = """<html>
<body>
<h1>Chapter 1</h1>
<p>Introduction to chapter 1.</p>

<h2>Section 1.1</h2>
<p>Content of section 1.1.</p>

<h3>Subsection 1.1.1</h3>
<p>Detailed content.</p>

<h2>Section 1.2</h2>
<p>Content of section 1.2.</p>

<h1>Chapter 2</h1>
<p>Second chapter content.</p>
</body>
</html>"""
        sections = parse_html_structure(content)

        assert len(sections) > 0
        paths = [s.heading_path for s in sections]
        # Should have nested paths
        assert any(len(path) >= 2 for path in paths)

    def test_parse_html_with_ids(self):
        """Test parsing HTML with id attributes."""
        content = """<html>
<body>
<h1 id="overview">Overview</h1>
<p>This section has an ID.</p>

<h2 id="details">Details</h2>
<p>More details here.</p>
</body>
</html>"""
        sections = parse_html_structure(content)

        assert len(sections) > 0

    def test_parse_html_no_headings(self):
        """Test parsing HTML without headings."""
        content = "<html><body><p>Just plain text without headings.</p></body></html>"
        sections = parse_html_structure(content)
        # Should return entire content as one section
        assert len(sections) == 1
        assert "plain text" in sections[0].text.lower()

    def test_parse_invalid_html(self):
        """Test parsing invalid HTML."""
        content = "<html><body><h1>Unclosed heading<p>Some text"
        sections = parse_html_structure(content)
        # Should handle gracefully
        assert isinstance(sections, list)


class TestSectionChunking:
    """Test section chunking by tokens."""

    def test_small_section_not_split(self):
        """Test that small sections are not split."""
        from data.structure_chunkers import StructuredSection

        section = StructuredSection(
            text="This is a small section that should not be split.",
            heading_path=["Introduction"],
            heading_level=1,
            anchors=[],
            start_position=0,
        )

        chunks = chunk_section_by_tokens(section, min_tokens=600, max_tokens=1200)

        assert len(chunks) == 1
        assert chunks[0].text == section.text

    def test_large_section_split(self):
        """Test that large sections are split into multiple chunks."""
        from data.structure_chunkers import StructuredSection

        # Create a large section (simulate 2000 tokens ~= 8000 chars)
        large_text = "This is a sentence. " * 400  # ~8000 chars

        section = StructuredSection(
            text=large_text,
            heading_path=["Long Chapter"],
            heading_level=1,
            anchors=[],
            start_position=0,
        )

        chunks = chunk_section_by_tokens(section, min_tokens=600, max_tokens=1200)

        # Should be split into multiple chunks
        assert len(chunks) > 1
        # All chunks should have same heading path
        assert all(c.heading_path == section.heading_path for c in chunks)

    def test_split_with_paragraph_breaks(self):
        """Test that chunking prefers paragraph breaks."""
        from data.structure_chunkers import StructuredSection

        # Create text with paragraph breaks
        text = "Paragraph 1.\n\n" + ("Word " * 200) + "\n\nParagraph 2.\n\n" + ("Word " * 200)

        section = StructuredSection(
            text=text,
            heading_path=["Chapter"],
            heading_level=1,
            anchors=[],
            start_position=0,
        )

        chunks = chunk_section_by_tokens(section, min_tokens=200, max_tokens=400)

        # Should result in multiple chunks
        assert len(chunks) > 1


class TestDocumentChunking:
    """Test end-to-end document chunking."""

    def test_chunk_markdown_document(self):
        """Test chunking a Markdown document."""
        doc = Document(
            id="doc:test123",
            content="""# Introduction

This is the introduction to the document.

## Background

Some background information about the topic.

## Methodology

Detailed methodology section with several paragraphs.

# Results

The results of the study.

## Analysis

Analysis of the results.

# Conclusion

Final conclusions and future work.
""",
            metadata={"file_name": "test.md", "source": "test.md"},
        )

        chunks = chunk_document_structured(doc, doc_type="markdown")

        assert len(chunks) > 0
        # All chunks should have structural metadata
        assert all("heading_path" in c.metadata for c in chunks)
        assert all("doc_type" in c.metadata for c in chunks)
        assert all(c.metadata["doc_type"] == "markdown" for c in chunks)
        # Check that heading_level is present
        assert all("heading_level" in c.metadata for c in chunks)

    def test_chunk_html_document(self):
        """Test chunking an HTML document."""
        doc = Document(
            id="doc:html456",
            content="""<html>
<body>
<h1>Introduction</h1>
<p>This is the introduction to the document.</p>

<h2>Background</h2>
<p>Some background information about the topic.</p>

<h2>Methodology</h2>
<p>Detailed methodology section.</p>

<h1>Conclusion</h1>
<p>Final conclusions.</p>
</body>
</html>""",
            metadata={"file_name": "test.html", "source": "test.html"},
        )

        chunks = chunk_document_structured(doc, doc_type="html")

        assert len(chunks) > 0
        assert all("heading_path" in c.metadata for c in chunks)
        assert all(c.metadata["doc_type"] == "html" for c in chunks)

    def test_chunk_plain_text_document(self):
        """Test chunking a plain text document."""
        doc = Document(
            id="doc:txt789",
            content="This is plain text without any structure. " * 100,
            metadata={"file_name": "test.txt", "source": "test.txt"},
        )

        chunks = chunk_document_structured(doc, doc_type="text")

        assert len(chunks) > 0
        # Plain text should still have metadata
        assert all("doc_type" in c.metadata for c in chunks)
        assert all(c.metadata["doc_type"] == "text" for c in chunks)

    def test_chunk_with_custom_token_limits(self):
        """Test chunking with custom token limits."""
        doc = Document(
            id="doc:custom",
            content="# Section\n\n" + ("Word " * 500),  # ~2000 chars
            metadata={"file_name": "test.md"},
        )

        chunks = chunk_document_structured(
            doc,
            doc_type="markdown",
            min_tokens=200,
            max_tokens=400,
        )

        assert len(chunks) > 0
        # Should split based on token limits
        assert all("min_tokens" in c.metadata for c in chunks)
        assert all(c.metadata["min_tokens"] == 200 for c in chunks)

    def test_empty_document(self):
        """Test chunking an empty document."""
        doc = Document(
            id="doc:empty",
            content="",
            metadata={"file_name": "empty.md"},
        )

        chunks = chunk_document_structured(doc, doc_type="markdown")

        # Should handle empty documents gracefully
        assert isinstance(chunks, list)


class TestDocTypeDetection:
    """Test document type detection."""

    def test_detect_markdown_from_extension(self):
        """Test detecting Markdown from file extension."""
        doc = Document(
            id="doc:1",
            content="# Heading\n\nContent",
            metadata={"file_name": "test.md"},
        )

        doc_type = detect_doc_type(doc)
        assert doc_type == "markdown"

    def test_detect_html_from_extension(self):
        """Test detecting HTML from file extension."""
        doc = Document(
            id="doc:2",
            content="<html><body><h1>Heading</h1></body></html>",
            metadata={"file_name": "test.html"},
        )

        doc_type = detect_doc_type(doc)
        assert doc_type == "html"

    def test_detect_markdown_from_content(self):
        """Test detecting Markdown from content heuristics."""
        doc = Document(
            id="doc:3",
            content="# Heading\n\n## Subheading\n\nContent here.",
            metadata={"file_name": "unknown"},
        )

        doc_type = detect_doc_type(doc)
        assert doc_type == "markdown"

    def test_detect_html_from_content(self):
        """Test detecting HTML from content heuristics."""
        doc = Document(
            id="doc:4",
            content="<html><head><title>Test</title></head><body><h1>Content</h1></body></html>",
            metadata={"file_name": "unknown"},
        )

        doc_type = detect_doc_type(doc)
        assert doc_type == "html"

    def test_detect_plain_text_fallback(self):
        """Test falling back to plain text."""
        doc = Document(
            id="doc:5",
            content="Just plain text without any markup.",
            metadata={"file_name": "test.txt"},
        )

        doc_type = detect_doc_type(doc)
        assert doc_type == "text"

    def test_detect_from_source_metadata(self):
        """Test detecting from source metadata."""
        doc = Document(
            id="doc:6",
            content="Content here",
            metadata={"source": "path/to/file.markdown"},
        )

        doc_type = detect_doc_type(doc)
        assert doc_type == "markdown"


class TestMetadataPreservation:
    """Test that document metadata is preserved in chunks."""

    def test_metadata_copied_to_chunks(self):
        """Test that document metadata is copied to chunks."""
        doc = Document(
            id="doc:meta",
            content="# Heading\n\nContent here.",
            metadata={
                "file_name": "test.md",
                "source": "test.md",
                "file_path": "/path/to/test.md",
                "custom_field": "custom_value",
            },
        )

        chunks = chunk_document_structured(doc, doc_type="markdown")

        assert len(chunks) > 0
        # Check that original metadata is preserved
        for chunk in chunks:
            assert chunk.metadata["file_name"] == "test.md"
            assert chunk.metadata["source"] == "test.md"
            assert chunk.metadata["custom_field"] == "custom_value"

    def test_chunk_specific_metadata_added(self):
        """Test that chunk-specific metadata is added."""
        doc = Document(
            id="doc:specific",
            content="# Heading\n\nContent here.",
            metadata={"file_name": "test.md"},
        )

        chunks = chunk_document_structured(doc, doc_type="markdown")

        assert len(chunks) > 0
        for chunk in chunks:
            # Check chunk-specific metadata
            assert "chunk_id" in chunk.metadata
            assert "chunk_hash" in chunk.metadata
            assert "doc_id" in chunk.metadata
            assert "heading_path" in chunk.metadata
            assert "heading_level" in chunk.metadata
            assert "ingest_time" in chunk.metadata


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
