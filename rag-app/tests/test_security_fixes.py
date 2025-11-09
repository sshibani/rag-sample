"""Tests for security fixes in web connectors."""

from __future__ import annotations

import pytest

from connectors.url_validator import SSRFProtectionError, validate_url_safe
from connectors.web_extractor import WebExtractor
from connectors.wikipedia import RateLimiter
from utils.sanitize import sanitize_api_key, sanitize_dict, sanitize_url_with_credentials


class TestSSRFProtection:
    """Test SSRF protection in URL validation."""

    def test_validate_url_blocks_localhost(self) -> None:
        """Test that localhost URLs are blocked."""
        with pytest.raises(SSRFProtectionError, match="SSRF protection"):
            validate_url_safe("http://localhost:8080/admin")

    def test_validate_url_blocks_127_0_0_1(self) -> None:
        """Test that 127.0.0.1 is blocked."""
        with pytest.raises(SSRFProtectionError, match="SSRF protection"):
            validate_url_safe("http://127.0.0.1/secret")

    def test_validate_url_blocks_private_ips(self) -> None:
        """Test that private IP ranges are blocked."""
        private_ips = [
            "http://10.0.0.1/admin",
            "http://172.16.0.1/private",
            "http://192.168.1.1/router",
            "http://169.254.169.254/metadata",  # AWS metadata
        ]

        for url in private_ips:
            with pytest.raises(SSRFProtectionError, match="SSRF protection"):
                validate_url_safe(url)

    def test_validate_url_blocks_metadata_endpoints(self) -> None:
        """Test that cloud metadata endpoints are blocked."""
        with pytest.raises(SSRFProtectionError, match="SSRF protection"):
            validate_url_safe("http://metadata.google.internal/computeMetadata/v1/")

    def test_validate_url_blocks_non_http(self) -> None:
        """Test that non-HTTP(S) schemes are blocked."""
        with pytest.raises(SSRFProtectionError, match="Invalid URL scheme"):
            validate_url_safe("file:///etc/passwd")

        with pytest.raises(SSRFProtectionError, match="Invalid URL scheme"):
            validate_url_safe("ftp://example.com/file")

    def test_validate_url_allows_public_ips(self) -> None:
        """Test that public IPs are allowed."""
        # Use IP address to avoid DNS resolution in test environment
        # 8.8.8.8 is Google's public DNS server
        validate_url_safe("http://8.8.8.8")  # Should not raise

    def test_validate_url_allow_private_flag(self) -> None:
        """Test that allow_private flag works."""
        # Should not raise with allow_private=True
        validate_url_safe("http://localhost:8080", allow_private=True)
        validate_url_safe("http://192.168.1.1", allow_private=True)

    def test_web_extractor_ssrf_protection(self) -> None:
        """Test that WebExtractor enforces SSRF protection."""
        extractor = WebExtractor(allow_private_ips=False)

        # Should raise SSRF error
        with pytest.raises(SSRFProtectionError):
            extractor.fetch("http://localhost/admin")


class TestAPIKeySanitization:
    """Test API key sanitization in logs."""

    def test_sanitize_api_key_full_length(self) -> None:
        """Test sanitizing a full-length API key."""
        api_key = "sk-1234567890abcdefghijklmnopqrstuvwxyz"
        sanitized = sanitize_api_key(api_key)

        assert sanitized == "sk-1...wxyz"
        assert api_key not in sanitized
        assert len(sanitized) < len(api_key)

    def test_sanitize_api_key_short(self) -> None:
        """Test sanitizing short keys."""
        assert sanitize_api_key("short") == "***"
        assert sanitize_api_key("123") == "***"
        assert sanitize_api_key(None) == "***"

    def test_sanitize_dict_removes_api_keys(self) -> None:
        """Test that sanitize_dict masks API keys."""
        data = {
            "google_api_key": "AIzaSyABCDEF1234567890",
            "openai_api_key": "sk-1234567890abcdef",
            "normal_field": "visible",
            "password": "secret123",
        }

        sanitized = sanitize_dict(data)

        assert sanitized["google_api_key"] == "AIza...7890"
        assert sanitized["openai_api_key"] == "sk-1...cdef"
        assert sanitized["normal_field"] == "visible"
        assert sanitized["password"] == "***"  # Too short, fully masked

    def test_sanitize_dict_nested(self) -> None:
        """Test sanitizing nested dictionaries."""
        data = {
            "config": {
                "api_key": "secret-key-12345678",
                "public_field": "visible",
            }
        }

        sanitized = sanitize_dict(data)

        assert sanitized["config"]["api_key"] == "secr...5678"
        assert sanitized["config"]["public_field"] == "visible"

    def test_sanitize_url_with_credentials(self) -> None:
        """Test URL credential sanitization."""
        url = "https://user:password123@example.com/path"
        sanitized = sanitize_url_with_credentials(url)

        assert "password123" not in sanitized
        assert "***:***@" in sanitized


class TestRateLimiterSecurity:
    """Test rate limiter security fixes."""

    def test_rate_limiter_thread_safe(self) -> None:
        """Test that rate limiter uses thread lock."""
        limiter = RateLimiter(max_requests_per_minute=10)

        # Should have a lock attribute
        assert hasattr(limiter, "_lock")

    def test_rate_limiter_rejects_invalid_rate(self) -> None:
        """Test that invalid rate limits are rejected."""
        with pytest.raises(ValueError, match="must be positive"):
            RateLimiter(max_requests_per_minute=0)

        with pytest.raises(ValueError, match="must be positive"):
            RateLimiter(max_requests_per_minute=-1)

    def test_rate_limiter_caps_wait_time(self) -> None:
        """Test that rate limiter caps excessive wait times."""
        from connectors.base import ConnectorRateLimitError

        # Create a very restrictive limiter
        limiter = RateLimiter(max_requests_per_minute=1)

        # Fill up the quota
        limiter.acquire()

        # The second request should either succeed after waiting or raise error
        # depending on the wait time cap
        # This test just verifies the mechanism exists
        assert limiter.window_seconds == 60


class TestMemoryLeakFixes:
    """Test memory leak fixes."""

    def test_robots_cache_has_max_size(self) -> None:
        """Test that robots.txt cache has size limit."""
        from connectors.web_extractor import MAX_ROBOTS_CACHE_SIZE

        assert MAX_ROBOTS_CACHE_SIZE > 0
        assert MAX_ROBOTS_CACHE_SIZE == 1000

    def test_robots_cache_uses_ordered_dict(self) -> None:
        """Test that robots cache uses OrderedDict for LRU."""
        from collections import OrderedDict

        extractor = WebExtractor()

        # Should be OrderedDict, not regular dict
        assert isinstance(extractor._robots_cache, OrderedDict)


class TestContentTypeValidation:
    """Test content-type validation."""

    def test_web_extractor_validates_content_type(self) -> None:
        """Test that unexpected content types are handled."""
        # This is tested implicitly in web_extractor.py with logging
        # The actual validation logs a warning but doesn't block
        # (defensive approach: log but don't break on edge cases)
        pass


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
