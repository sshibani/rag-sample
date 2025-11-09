"""Utilities for sanitizing sensitive data in logs."""

from __future__ import annotations

import re


def sanitize_api_key(value: str | None) -> str:
    """
    Sanitize API key for logging.

    Shows only first 4 and last 4 characters.

    Args:
        value: API key or sensitive value

    Returns:
        Sanitized string safe for logging
    """
    if not value or len(value) < 12:
        return "***"

    return f"{value[:4]}...{value[-4:]}"


def sanitize_url_with_credentials(url: str) -> str:
    """
    Remove credentials from URL for logging.

    Args:
        url: URL that may contain credentials

    Returns:
        URL with credentials removed
    """
    # Pattern to match URLs with credentials: http://user:pass@host
    pattern = r"(https?://)([^:]+):([^@]+)@"
    return re.sub(pattern, r"\1***:***@", url)


def sanitize_dict(data: dict, sensitive_keys: set[str] | None = None) -> dict:
    """
    Sanitize dictionary by masking sensitive keys.

    Args:
        data: Dictionary to sanitize
        sensitive_keys: Set of keys to sanitize (default: common API keys)

    Returns:
        New dict with sensitive values sanitized
    """
    if sensitive_keys is None:
        sensitive_keys = {
            "api_key",
            "apikey",
            "api-key",
            "password",
            "secret",
            "token",
            "auth",
            "authorization",
            "google_api_key",
            "openai_api_key",
            "cohere_api_key",
            "jina_api_key",
            "voyage_api_key",
        }

    sanitized = {}
    for key, value in data.items():
        key_lower = key.lower().replace("_", "").replace("-", "")

        # Check if key contains sensitive terms
        is_sensitive = any(sens in key_lower for sens in {k.replace("_", "").replace("-", "") for k in sensitive_keys})

        if is_sensitive and isinstance(value, str):
            sanitized[key] = sanitize_api_key(value)
        elif isinstance(value, dict):
            sanitized[key] = sanitize_dict(value, sensitive_keys)
        else:
            sanitized[key] = value

    return sanitized


__all__ = ["sanitize_api_key", "sanitize_url_with_credentials", "sanitize_dict"]
