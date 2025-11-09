"""URL validation and SSRF protection."""

from __future__ import annotations

import ipaddress
import socket
from urllib.parse import urlparse

from connectors.base import ConnectorError


class SSRFProtectionError(ConnectorError):
    """Raised when URL fails SSRF protection checks."""

    pass


# Private IP ranges to block
PRIVATE_IP_RANGES = [
    ipaddress.ip_network("127.0.0.0/8"),  # Loopback
    ipaddress.ip_network("10.0.0.0/8"),  # Private
    ipaddress.ip_network("172.16.0.0/12"),  # Private
    ipaddress.ip_network("192.168.0.0/16"),  # Private
    ipaddress.ip_network("169.254.0.0/16"),  # Link-local (AWS metadata)
    ipaddress.ip_network("::1/128"),  # IPv6 loopback
    ipaddress.ip_network("fc00::/7"),  # IPv6 private
    ipaddress.ip_network("fe80::/10"),  # IPv6 link-local
]

# Blocked hostnames
BLOCKED_HOSTNAMES = {
    "localhost",
    "metadata.google.internal",  # GCP metadata
    "169.254.169.254",  # AWS/Azure metadata
}


def validate_url_safe(url: str, allow_private: bool = False) -> None:
    """
    Validate URL for SSRF protection.

    Blocks access to:
    - Private IP ranges (127.0.0.0/8, 10.0.0.0/8, etc.)
    - Localhost
    - Cloud metadata endpoints
    - Non-HTTP(S) schemes

    Args:
        url: URL to validate
        allow_private: If True, allow private IPs (use only for testing)

    Raises:
        SSRFProtectionError: If URL fails validation
        ConnectorError: If URL is malformed
    """
    # Parse URL
    try:
        parsed = urlparse(url)
    except Exception as exc:
        raise ConnectorError(f"Malformed URL: {url}") from exc

    # Check scheme
    if parsed.scheme not in ("http", "https"):
        raise SSRFProtectionError(f"Invalid URL scheme: {parsed.scheme}. Only http(s) allowed.")

    # Check hostname exists
    if not parsed.netloc:
        raise ConnectorError(f"Invalid URL: missing hostname in {url}")

    hostname = parsed.hostname
    if not hostname:
        raise ConnectorError(f"Invalid URL: could not extract hostname from {url}")

    # Skip all private/blocked checks if explicitly allowed (for testing)
    if allow_private:
        return

    # Check blocked hostnames
    if hostname.lower() in BLOCKED_HOSTNAMES:
        raise SSRFProtectionError(f"Access to {hostname} is blocked (SSRF protection)")

    # Resolve hostname to IP
    try:
        # Get all IP addresses for the hostname
        addr_info = socket.getaddrinfo(hostname, None)
        ip_addresses = {info[4][0] for info in addr_info}
    except socket.gaierror as exc:
        raise ConnectorError(f"Failed to resolve hostname: {hostname}") from exc

    # Check each resolved IP against private ranges
    for ip_str in ip_addresses:
        try:
            ip_addr = ipaddress.ip_address(ip_str)

            # Check if IP is in any private range
            for private_range in PRIVATE_IP_RANGES:
                if ip_addr in private_range:
                    raise SSRFProtectionError(
                        f"Access to private IP {ip_addr} is blocked (SSRF protection). "
                        f"Hostname {hostname} resolves to private address."
                    )
        except ValueError:
            # Invalid IP format, skip
            continue


__all__ = ["validate_url_safe", "SSRFProtectionError"]
