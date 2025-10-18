"""Translation cache using SQLite for fast repeated phrase lookup."""
import sqlite3
import hashlib
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, Tuple

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Database file path
DB_PATH = Path(__file__).parent.parent / "translation_cache.db"

# Connection pool (thread-local storage would be better for production)
_connection: Optional[sqlite3.Connection] = None


def get_connection() -> sqlite3.Connection:
    """
    Get or create SQLite database connection.

    Returns:
        SQLite connection instance
    """
    global _connection

    if _connection is None:
        _connection = sqlite3.connect(str(DB_PATH), check_same_thread=False)
        _connection.row_factory = sqlite3.Row
        logger.info(f"Database connection established: {DB_PATH}")

    return _connection


def init_cache() -> bool:
    """
    Initialize the translation cache database.

    Creates the translations table if it doesn't exist.
    Table schema:
    - cache_key: Hash of (source_lang, target_lang, text)
    - source_lang: ISO 639-1 source language code
    - target_lang: ISO 639-1 target language code
    - source_text: Original text to translate
    - translation: Translated text
    - timestamp: When the translation was cached
    - hit_count: Number of times this cached entry was used

    Returns:
        True if initialization successful, False otherwise
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Create translations table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS translations (
                cache_key TEXT PRIMARY KEY,
                source_lang TEXT NOT NULL,
                target_lang TEXT NOT NULL,
                source_text TEXT NOT NULL,
                translation TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                hit_count INTEGER DEFAULT 0,
                created_at TEXT NOT NULL
            )
        """)

        # Create index for faster lookups
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_langs
            ON translations(source_lang, target_lang)
        """)

        # Create index for timestamp queries
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_timestamp
            ON translations(timestamp)
        """)

        conn.commit()
        logger.info("Translation cache initialized successfully")
        return True

    except Exception as e:
        logger.error(f"Failed to initialize cache: {e}")
        return False


def generate_cache_key(source_lang: str, target_lang: str, text: str) -> str:
    """
    Generate a unique cache key for a translation request.

    Uses SHA256 hash of the combination of language codes and text.

    Args:
        source_lang: Source language code
        target_lang: Target language code
        text: Text to translate

    Returns:
        Cache key (hex string)
    """
    combined = f"{source_lang}:{target_lang}:{text}"
    return hashlib.sha256(combined.encode("utf-8")).hexdigest()


def get_cached_translation(
    source_lang: str,
    target_lang: str,
    text: str
) -> Optional[str]:
    """
    Retrieve cached translation if available.

    Args:
        source_lang: ISO 639-1 source language code
        target_lang: ISO 639-1 target language code
        text: Text to translate

    Returns:
        Cached translation if found, None otherwise
    """
    try:
        cache_key = generate_cache_key(source_lang, target_lang, text)
        conn = get_connection()
        cursor = conn.cursor()

        # Retrieve cached translation
        cursor.execute("""
            SELECT translation, timestamp, hit_count
            FROM translations
            WHERE cache_key = ?
        """, (cache_key,))

        row = cursor.fetchone()

        if row:
            translation = row["translation"]
            timestamp = row["timestamp"]
            hit_count = row["hit_count"]

            # Update hit count
            cursor.execute("""
                UPDATE translations
                SET hit_count = hit_count + 1,
                    timestamp = ?
                WHERE cache_key = ?
            """, (datetime.utcnow().isoformat(), cache_key))

            conn.commit()

            logger.info(
                f"Cache HIT: {source_lang}->{target_lang} "
                f"(hits: {hit_count + 1}, cached: {timestamp})"
            )
            return translation

        logger.debug(f"Cache MISS: {source_lang}->{target_lang}")
        return None

    except Exception as e:
        logger.error(f"Cache retrieval error: {e}")
        return None


def store_translation(
    source_lang: str,
    target_lang: str,
    text: str,
    translation: str
) -> bool:
    """
    Store a translation in the cache.

    Args:
        source_lang: ISO 639-1 source language code
        target_lang: ISO 639-1 target language code
        text: Original text
        translation: Translated text

    Returns:
        True if stored successfully, False otherwise
    """
    try:
        cache_key = generate_cache_key(source_lang, target_lang, text)
        conn = get_connection()
        cursor = conn.cursor()
        now = datetime.utcnow().isoformat()

        # Insert or replace translation
        cursor.execute("""
            INSERT OR REPLACE INTO translations
            (cache_key, source_lang, target_lang, source_text, translation,
             timestamp, hit_count, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        """, (
            cache_key,
            source_lang,
            target_lang,
            text,
            translation,
            now,
            now
        ))

        conn.commit()
        logger.debug(f"Cache STORE: {source_lang}->{target_lang}")
        return True

    except Exception as e:
        logger.error(f"Cache storage error: {e}")
        return False


def get_cache_stats() -> dict:
    """
    Get cache statistics.

    Returns:
        Dictionary containing:
        - total_entries: Total number of cached translations
        - total_hits: Sum of all hit counts
        - languages: Number of unique language pairs
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()

        # Total entries
        cursor.execute("SELECT COUNT(*) as count FROM translations")
        total_entries = cursor.fetchone()["count"]

        # Total hits
        cursor.execute("SELECT SUM(hit_count) as total FROM translations")
        total_hits = cursor.fetchone()["total"] or 0

        # Unique language pairs
        cursor.execute("""
            SELECT COUNT(DISTINCT source_lang || '-' || target_lang) as count
            FROM translations
        """)
        languages = cursor.fetchone()["count"]

        return {
            "total_entries": total_entries,
            "total_hits": total_hits,
            "language_pairs": languages
        }

    except Exception as e:
        logger.error(f"Failed to get cache stats: {e}")
        return {
            "total_entries": 0,
            "total_hits": 0,
            "language_pairs": 0
        }


def clear_cache(older_than_days: Optional[int] = None) -> int:
    """
    Clear cache entries.

    Args:
        older_than_days: Only clear entries older than this many days.
                        If None, clears all entries.

    Returns:
        Number of entries deleted
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()

        if older_than_days is None:
            # Clear all entries
            cursor.execute("DELETE FROM translations")
        else:
            # Clear old entries
            from datetime import timedelta
            cutoff = (datetime.utcnow() - timedelta(days=older_than_days)).isoformat()
            cursor.execute(
                "DELETE FROM translations WHERE timestamp < ?",
                (cutoff,)
            )

        deleted_count = cursor.rowcount
        conn.commit()

        logger.info(f"Cleared {deleted_count} cache entries")
        return deleted_count

    except Exception as e:
        logger.error(f"Failed to clear cache: {e}")
        return 0


def get_popular_translations(limit: int = 10) -> list:
    """
    Get most frequently accessed translations.

    Args:
        limit: Maximum number of results to return

    Returns:
        List of dictionaries containing popular translation info
    """
    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT source_lang, target_lang, source_text, translation,
                   hit_count, timestamp
            FROM translations
            WHERE hit_count > 0
            ORDER BY hit_count DESC
            LIMIT ?
        """, (limit,))

        rows = cursor.fetchall()
        return [
            {
                "source_lang": row["source_lang"],
                "target_lang": row["target_lang"],
                "source_text": row["source_text"],
                "translation": row["translation"],
                "hit_count": row["hit_count"],
                "last_accessed": row["timestamp"]
            }
            for row in rows
        ]

    except Exception as e:
        logger.error(f"Failed to get popular translations: {e}")
        return []


def close_connection():
    """Close the database connection."""
    global _connection
    if _connection:
        _connection.close()
        _connection = None
        logger.info("Database connection closed")
