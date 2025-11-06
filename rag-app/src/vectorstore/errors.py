from __future__ import annotations


class VectorStoreError(RuntimeError):
    """Raised when vector store interactions fail."""


class VectorStoreConnectionError(VectorStoreError):
    """Raised when the vector store cannot be reached."""


__all__ = ["VectorStoreError", "VectorStoreConnectionError"]
