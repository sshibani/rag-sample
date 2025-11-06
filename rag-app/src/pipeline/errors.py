from __future__ import annotations


class PipelineError(RuntimeError):
    """Base class for pipeline failures."""


class IngestPipelineError(PipelineError):
    """Raised when the ingest pipeline fails."""


class QueryPipelineError(PipelineError):
    """Raised when the query pipeline fails."""


__all__ = ["PipelineError", "IngestPipelineError", "QueryPipelineError"]
