"""Caching layer for web content with SQLite backend."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import time
from pathlib import Path
from typing import Any, Dict, Optional

from config.settings import get_settings
from data.loaders import Document
from utils.logging import get_logger

LOGGER = get_logger("cache")


class CacheManager:
    """
    Manage cached web content using SQLite.

    Caches fetched content with TTL (time-to-live) to avoid redundant
    web requests. Supports cache invalidation and cleanup.
    """

    def __init__(self, db_path: Optional[str] = None):
        """
        Initialize cache manager.

        Args:
            db_path: Path to SQLite database file (default: from settings)
        """
        settings = get_settings()
        self.db_path = db_path or settings.cache_db_path

        # Ensure cache directory exists
        cache_dir = Path(self.db_path).parent
        cache_dir.mkdir(parents=True, exist_ok=True)

        # Initialize database
        self._init_db()

        LOGGER.debug("Initialized CacheManager at: %s", self.db_path)

    def _init_db(self) -> None:
        """Initialize database schema."""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS cache (
                    source_type TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    fetched_at INTEGER NOT NULL,
                    ttl INTEGER NOT NULL,
                    content_json TEXT NOT NULL,
                    PRIMARY KEY (source_type, source_id)
                )
                """
            )

            # Create index for faster lookups
            cursor.execute(
                """
                CREATE INDEX IF NOT EXISTS idx_cache_fetched_at
                ON cache(fetched_at)
                """
            )

            conn.commit()

    def get(self, source_type: str, source_id: str) -> Optional[Document]:
        """
        Retrieve cached content.

        Args:
            source_type: Type of source (e.g., "wikipedia", "web", "google_search")
            source_id: Unique identifier for the source (e.g., article title, URL)

        Returns:
            Cached Document if found and not expired, None otherwise
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT content_json, fetched_at, ttl
                FROM cache
                WHERE source_type = ? AND source_id = ?
                """,
                (source_type, source_id),
            )

            row = cursor.fetchone()

            if not row:
                LOGGER.debug("Cache miss: %s:%s", source_type, source_id)
                return None

            content_json, fetched_at, ttl = row

            # Check if expired
            now = int(time.time())
            if now - fetched_at > ttl:
                LOGGER.debug("Cache expired: %s:%s", source_type, source_id)
                # Delete expired entry
                self.invalidate(source_type, source_id)
                return None

            LOGGER.debug("Cache hit: %s:%s", source_type, source_id)

            # Deserialize document
            doc_data = json.loads(content_json)
            return Document(
                id=doc_data["id"],
                content=doc_data["content"],
                metadata=doc_data["metadata"],
            )

    def set(
        self,
        source_type: str,
        source_id: str,
        document: Document,
        ttl: Optional[int] = None,
    ) -> None:
        """
        Store content in cache.

        Args:
            source_type: Type of source
            source_id: Unique identifier for the source
            document: Document to cache
            ttl: Time-to-live in seconds (default: from settings based on source_type)
        """
        if ttl is None:
            ttl = self._get_default_ttl(source_type)

        # Compute content hash
        content_hash = hashlib.sha256(document.content.encode("utf-8")).hexdigest()

        # Serialize document
        doc_data = {
            "id": document.id,
            "content": document.content,
            "metadata": document.metadata,
        }
        content_json = json.dumps(doc_data)

        fetched_at = int(time.time())

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                INSERT OR REPLACE INTO cache
                (source_type, source_id, content_hash, fetched_at, ttl, content_json)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (source_type, source_id, content_hash, fetched_at, ttl, content_json),
            )

            conn.commit()

        LOGGER.debug("Cached: %s:%s (ttl=%d)", source_type, source_id, ttl)

    def invalidate(self, source_type: str, source_id: str) -> bool:
        """
        Invalidate (delete) cached content.

        Args:
            source_type: Type of source
            source_id: Unique identifier for the source

        Returns:
            True if entry was deleted, False if not found
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute(
                """
                DELETE FROM cache
                WHERE source_type = ? AND source_id = ?
                """,
                (source_type, source_id),
            )

            conn.commit()
            deleted = cursor.rowcount > 0

        if deleted:
            LOGGER.debug("Invalidated: %s:%s", source_type, source_id)
        else:
            LOGGER.debug("Not found for invalidation: %s:%s", source_type, source_id)

        return deleted

    def cleanup_expired(self) -> int:
        """
        Clean up expired cache entries.

        Returns:
            Number of entries deleted
        """
        now = int(time.time())

        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Find expired entries
            cursor.execute(
                """
                SELECT source_type, source_id, fetched_at, ttl
                FROM cache
                """,
            )

            expired = []
            for row in cursor.fetchall():
                source_type, source_id, fetched_at, ttl = row
                if now - fetched_at > ttl:
                    expired.append((source_type, source_id))

            # Delete expired entries
            if expired:
                cursor.executemany(
                    """
                    DELETE FROM cache
                    WHERE source_type = ? AND source_id = ?
                    """,
                    expired,
                )
                conn.commit()

        count = len(expired)
        if count > 0:
            LOGGER.info("Cleaned up %d expired cache entries", count)

        return count

    def clear_all(self) -> int:
        """
        Clear all cache entries.

        Returns:
            Number of entries deleted
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            cursor.execute("SELECT COUNT(*) FROM cache")
            count = cursor.fetchone()[0]

            cursor.execute("DELETE FROM cache")
            conn.commit()

        LOGGER.info("Cleared all cache entries (%d)", count)
        return count

    def get_stats(self) -> Dict[str, Any]:
        """
        Get cache statistics.

        Returns:
            Dict with cache stats (total_entries, by_source_type, oldest, newest)
        """
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()

            # Total entries
            cursor.execute("SELECT COUNT(*) FROM cache")
            total = cursor.fetchone()[0]

            # By source type
            cursor.execute(
                """
                SELECT source_type, COUNT(*)
                FROM cache
                GROUP BY source_type
                """
            )
            by_type = dict(cursor.fetchall())

            # Oldest and newest
            cursor.execute(
                """
                SELECT MIN(fetched_at), MAX(fetched_at)
                FROM cache
                """
            )
            oldest, newest = cursor.fetchone()

        return {
            "total_entries": total,
            "by_source_type": by_type,
            "oldest_timestamp": oldest,
            "newest_timestamp": newest,
        }

    def _get_default_ttl(self, source_type: str) -> int:
        """
        Get default TTL for source type.

        Args:
            source_type: Type of source

        Returns:
            TTL in seconds
        """
        settings = get_settings()

        if source_type == "wikipedia":
            return settings.cache_ttl_wikipedia
        elif source_type == "google_search":
            return settings.cache_ttl_google
        else:
            return settings.cache_ttl_web


__all__ = ["CacheManager"]
