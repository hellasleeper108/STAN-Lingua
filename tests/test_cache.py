"""Unit tests for cache module."""
import pytest
import sqlite3
from pathlib import Path
from datetime import datetime, timedelta
from app.cache import (
    init_cache,
    get_cached_translation,
    store_translation,
    get_cache_stats,
    clear_cache,
    get_popular_translations,
    generate_cache_key,
    close_connection,
    _connection
)


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """Create a temporary database for testing."""
    global _connection
    db_path = tmp_path / "test_cache.db"

    # Patch the DB_PATH in the cache module
    import app.cache as cache_module
    monkeypatch.setattr(cache_module, "DB_PATH", db_path)

    # Reset connection
    if _connection:
        _connection.close()
    cache_module._connection = None

    yield db_path

    # Cleanup
    if cache_module._connection:
        cache_module._connection.close()
        cache_module._connection = None


class TestInitCache:
    """Test cases for init_cache function."""

    def test_init_creates_database(self, temp_db):
        """Test that init creates the database file."""
        result = init_cache()

        assert result is True
        assert temp_db.exists()

    def test_init_creates_table(self, temp_db):
        """Test that init creates the translations table."""
        init_cache()

        from app.cache import get_connection
        conn = get_connection()
        cursor = conn.cursor()

        # Check table exists
        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='table' AND name='translations'
        """)
        assert cursor.fetchone() is not None

    def test_init_creates_indexes(self, temp_db):
        """Test that init creates indexes."""
        init_cache()

        from app.cache import get_connection
        conn = get_connection()
        cursor = conn.cursor()

        # Check indexes exist
        cursor.execute("""
            SELECT name FROM sqlite_master
            WHERE type='index' AND name IN ('idx_langs', 'idx_timestamp')
        """)
        indexes = cursor.fetchall()
        assert len(indexes) == 2

    def test_init_idempotent(self, temp_db):
        """Test that init can be called multiple times."""
        init_cache()
        result = init_cache()

        assert result is True


class TestGenerateCacheKey:
    """Test cases for generate_cache_key function."""

    def test_generate_key(self):
        """Test that cache key is generated."""
        key = generate_cache_key("en", "es", "Hello")

        assert isinstance(key, str)
        assert len(key) == 64  # SHA256 hex digest length

    def test_same_input_same_key(self):
        """Test that same input generates same key."""
        key1 = generate_cache_key("en", "es", "Hello")
        key2 = generate_cache_key("en", "es", "Hello")

        assert key1 == key2

    def test_different_input_different_key(self):
        """Test that different input generates different key."""
        key1 = generate_cache_key("en", "es", "Hello")
        key2 = generate_cache_key("en", "fr", "Hello")

        assert key1 != key2

    def test_case_sensitive(self):
        """Test that cache key is case-sensitive."""
        key1 = generate_cache_key("en", "es", "Hello")
        key2 = generate_cache_key("en", "es", "hello")

        assert key1 != key2


class TestStoreTranslation:
    """Test cases for store_translation function."""

    def test_store_translation(self, temp_db):
        """Test storing a translation."""
        init_cache()
        result = store_translation("en", "es", "Hello", "Hola")

        assert result is True

    def test_store_retrieves_correctly(self, temp_db):
        """Test that stored translation can be retrieved."""
        init_cache()
        store_translation("en", "es", "Hello", "Hola")

        cached = get_cached_translation("en", "es", "Hello")
        assert cached == "Hola"

    def test_store_replaces_existing(self, temp_db):
        """Test that storing overwrites existing translation."""
        init_cache()
        store_translation("en", "es", "Hello", "Hola")
        store_translation("en", "es", "Hello", "¡Hola!")

        cached = get_cached_translation("en", "es", "Hello")
        assert cached == "¡Hola!"


class TestGetCachedTranslation:
    """Test cases for get_cached_translation function."""

    def test_get_nonexistent_translation(self, temp_db):
        """Test getting a translation that doesn't exist."""
        init_cache()
        cached = get_cached_translation("en", "es", "Nonexistent")

        assert cached is None

    def test_get_existing_translation(self, temp_db):
        """Test getting an existing translation."""
        init_cache()
        store_translation("en", "es", "Hello", "Hola")

        cached = get_cached_translation("en", "es", "Hello")
        assert cached == "Hola"

    def test_get_increments_hit_count(self, temp_db):
        """Test that getting increments hit count."""
        init_cache()
        store_translation("en", "es", "Hello", "Hola")

        # Get twice
        get_cached_translation("en", "es", "Hello")
        get_cached_translation("en", "es", "Hello")

        # Check hit count
        from app.cache import get_connection, generate_cache_key
        conn = get_connection()
        cursor = conn.cursor()
        cache_key = generate_cache_key("en", "es", "Hello")

        cursor.execute(
            "SELECT hit_count FROM translations WHERE cache_key = ?",
            (cache_key,)
        )
        row = cursor.fetchone()
        assert row["hit_count"] == 2

    def test_get_different_language_pair(self, temp_db):
        """Test that different language pairs don't interfere."""
        init_cache()
        store_translation("en", "es", "Hello", "Hola")
        store_translation("en", "fr", "Hello", "Bonjour")

        cached_es = get_cached_translation("en", "es", "Hello")
        cached_fr = get_cached_translation("en", "fr", "Hello")

        assert cached_es == "Hola"
        assert cached_fr == "Bonjour"


class TestGetCacheStats:
    """Test cases for get_cache_stats function."""

    def test_stats_empty_cache(self, temp_db):
        """Test stats on empty cache."""
        init_cache()
        stats = get_cache_stats()

        assert stats["total_entries"] == 0
        assert stats["total_hits"] == 0
        assert stats["language_pairs"] == 0

    def test_stats_with_entries(self, temp_db):
        """Test stats with cached entries."""
        init_cache()
        store_translation("en", "es", "Hello", "Hola")
        store_translation("en", "fr", "Hello", "Bonjour")

        stats = get_cache_stats()

        assert stats["total_entries"] == 2
        assert stats["language_pairs"] == 2

    def test_stats_with_hits(self, temp_db):
        """Test stats with cache hits."""
        init_cache()
        store_translation("en", "es", "Hello", "Hola")
        get_cached_translation("en", "es", "Hello")
        get_cached_translation("en", "es", "Hello")

        stats = get_cache_stats()

        assert stats["total_hits"] == 2


class TestClearCache:
    """Test cases for clear_cache function."""

    def test_clear_all_entries(self, temp_db):
        """Test clearing all cache entries."""
        init_cache()
        store_translation("en", "es", "Hello", "Hola")
        store_translation("en", "fr", "Hello", "Bonjour")

        deleted = clear_cache()

        assert deleted == 2
        stats = get_cache_stats()
        assert stats["total_entries"] == 0

    def test_clear_empty_cache(self, temp_db):
        """Test clearing empty cache."""
        init_cache()
        deleted = clear_cache()

        assert deleted == 0

    def test_clear_old_entries(self, temp_db):
        """Test clearing only old entries."""
        init_cache()

        # Store a translation
        store_translation("en", "es", "Hello", "Hola")

        # Manually update timestamp to be old
        from app.cache import get_connection, generate_cache_key
        conn = get_connection()
        cursor = conn.cursor()
        cache_key = generate_cache_key("en", "es", "Hello")
        old_timestamp = (datetime.utcnow() - timedelta(days=31)).isoformat()

        cursor.execute(
            "UPDATE translations SET timestamp = ? WHERE cache_key = ?",
            (old_timestamp, cache_key)
        )
        conn.commit()

        # Store a recent translation
        store_translation("en", "fr", "Hello", "Bonjour")

        # Clear entries older than 30 days
        deleted = clear_cache(older_than_days=30)

        assert deleted == 1
        stats = get_cache_stats()
        assert stats["total_entries"] == 1


class TestGetPopularTranslations:
    """Test cases for get_popular_translations function."""

    def test_get_popular_empty_cache(self, temp_db):
        """Test getting popular translations from empty cache."""
        init_cache()
        popular = get_popular_translations()

        assert popular == []

    def test_get_popular_with_hits(self, temp_db):
        """Test getting popular translations."""
        init_cache()

        # Store and access translations
        store_translation("en", "es", "Hello", "Hola")
        get_cached_translation("en", "es", "Hello")
        get_cached_translation("en", "es", "Hello")

        store_translation("en", "fr", "Hello", "Bonjour")
        get_cached_translation("en", "fr", "Hello")

        popular = get_popular_translations(limit=10)

        assert len(popular) == 2
        assert popular[0]["hit_count"] == 2
        assert popular[0]["source_text"] == "Hello"
        assert popular[0]["translation"] == "Hola"

    def test_get_popular_respects_limit(self, temp_db):
        """Test that popular translations respects limit."""
        init_cache()

        # Store multiple translations
        for i in range(5):
            store_translation("en", "es", f"Text{i}", f"Texto{i}")
            get_cached_translation("en", "es", f"Text{i}")

        popular = get_popular_translations(limit=3)

        assert len(popular) == 3

    def test_get_popular_excludes_zero_hits(self, temp_db):
        """Test that popular translations excludes zero hit entries."""
        init_cache()

        # Store but don't access
        store_translation("en", "es", "Hello", "Hola")

        # Store and access
        store_translation("en", "fr", "Hello", "Bonjour")
        get_cached_translation("en", "fr", "Hello")

        popular = get_popular_translations()

        assert len(popular) == 1
        assert popular[0]["translation"] == "Bonjour"


class TestCacheIntegration:
    """Integration tests for cache functionality."""

    def test_full_cache_workflow(self, temp_db):
        """Test complete cache workflow."""
        # Initialize
        init_cache()

        # Store translations
        store_translation("en", "es", "Hello", "Hola")
        store_translation("en", "fr", "Goodbye", "Au revoir")

        # Retrieve translations
        cached1 = get_cached_translation("en", "es", "Hello")
        cached2 = get_cached_translation("en", "fr", "Goodbye")

        assert cached1 == "Hola"
        assert cached2 == "Au revoir"

        # Check stats
        stats = get_cache_stats()
        assert stats["total_entries"] == 2
        assert stats["total_hits"] == 2

        # Clear cache
        deleted = clear_cache()
        assert deleted == 2

    def test_unicode_text_handling(self, temp_db):
        """Test cache handles Unicode text correctly."""
        init_cache()

        # Store Unicode text
        store_translation("ja", "en", "こんにちは", "Hello")

        # Retrieve
        cached = get_cached_translation("ja", "en", "こんにちは")

        assert cached == "Hello"
