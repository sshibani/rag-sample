"""Base connector protocol for web content sources."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from data.loaders import Document


@runtime_checkable
class Connector(Protocol):
    """
    Protocol for web content connectors.

    All connectors must implement fetch() method that returns Document objects.
    """

    def fetch(self, *args, **kwargs) -> Document | list[Document]:
        """
        Fetch content from external source.

        Returns:
            Single Document or list of Documents

        Raises:
            ConnectorError: On fetch failures
        """
        ...


class ConnectorError(Exception):
    """Base exception for connector errors."""

    pass


class ConnectorTimeoutError(ConnectorError):
    """Raised when connector operation times out."""

    pass


class ConnectorNetworkError(ConnectorError):
    """Raised when network-related errors occur."""

    pass


class ConnectorAuthError(ConnectorError):
    """Raised when authentication fails."""

    pass


class ConnectorRateLimitError(ConnectorError):
    """Raised when rate limit is exceeded."""

    pass


__all__ = [
    "Connector",
    "ConnectorError",
    "ConnectorTimeoutError",
    "ConnectorNetworkError",
    "ConnectorAuthError",
    "ConnectorRateLimitError",
]
