from __future__ import annotations

import hashlib
import uuid
from typing import Iterable


def uuid4() -> str:
    """Return random UUID string."""
    return str(uuid.uuid4())


def deterministic_id(parts: Iterable[str]) -> str:
    """Create deterministic UUID by hashing parts.

    Returns a UUID v5 string (RFC 4122) that is deterministic and valid for Qdrant.
    Same input always produces the same UUID.
    """
    # Use UUID v5 with DNS namespace for deterministic UUID generation
    combined = "::".join(parts)
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, combined))
