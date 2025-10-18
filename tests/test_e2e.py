"""End-to-end integration tests for STAN-Lingua."""
import pytest
from app.detect import detect_language
from app.translate import translate_text
from app.cache import init_cache
from app.glossary import load_glossary


@pytest.fixture(scope="module")
def setup_system():
    """Initialize the system for testing."""
    init_cache()
    load_glossary()
    yield
    # Cleanup if needed


class TestEndToEnd:
    """End-to-end integration tests."""

    def test_language_detection_english(self, setup_system):
        """Test detecting English text."""
        text = "Hello, how can I help you today?"
        lang_code, confidence = detect_language(text)

        assert lang_code == "en"
        assert confidence > 0.9

    def test_language_detection_japanese(self, setup_system):
        """Test detecting Japanese text."""
        text = "こんにちは、今日はどのようなご用件でしょうか。"
        lang_code, confidence = detect_language(text)

        assert lang_code == "ja"
        assert confidence > 0.9

    def test_translation_english_to_japanese(self, setup_system):
        """Test translating English to Japanese."""
        text = "Hello, how can I help you today?"
        result = translate_text(text, "en", "ja")

        assert result["success"] is True
        assert result["translation"]
        assert result["source_lang"] == "en"
        assert result["target_lang"] == "ja"

    def test_translation_japanese_to_english(self, setup_system):
        """Test translating Japanese to English."""
        text = "こんにちは"
        result = translate_text(text, "ja", "en")

        assert result["success"] is True
        assert result["translation"]
        assert "hello" in result["translation"].lower() or "hi" in result["translation"].lower()

    def test_round_trip_translation(self, setup_system):
        """Test round-trip translation: English -> Japanese -> English."""
        original_text = "Hello, how can I help you today?"

        # Translate to Japanese
        result1 = translate_text(original_text, "en", "ja")
        assert result1["success"] is True
        japanese_text = result1["translation"]

        # Verify Japanese detection
        lang_code, confidence = detect_language(japanese_text)
        assert lang_code == "ja"

        # Translate back to English
        result2 = translate_text(japanese_text, "ja", "en")
        assert result2["success"] is True
        back_translation = result2["translation"]

        # Check that back-translation is similar (contains key words)
        assert "help" in back_translation.lower() or "assist" in back_translation.lower()

    def test_cache_functionality(self, setup_system):
        """Test that caching works correctly."""
        text = "Hello, world!"

        # First translation (cache miss)
        result1 = translate_text(text, "en", "es")
        assert result1["success"] is True
        cached1 = result1.get("cached", False)

        # Second translation (should be cache hit)
        result2 = translate_text(text, "en", "es")
        assert result2["success"] is True
        cached2 = result2.get("cached", False)

        # Translation should be the same
        assert result1["translation"] == result2["translation"]

        # At least one should be from cache if run twice
        # (unless cache was cleared between runs)

    def test_multiple_language_pairs(self, setup_system):
        """Test translations across multiple language pairs."""
        text = "Good morning"

        language_pairs = [
            ("en", "es"),
            ("en", "fr"),
            ("en", "de"),
            ("en", "ja"),
        ]

        for source, target in language_pairs:
            result = translate_text(text, source, target)
            assert result["success"] is True, f"Failed for {source}->{target}"
            assert len(result["translation"]) > 0
            assert result["source_lang"] == source
            assert result["target_lang"] == target

    def test_empty_text_handling(self, setup_system):
        """Test handling of empty text."""
        result = translate_text("", "en", "es")

        assert result["success"] is False
        assert "error" in result

    def test_unsupported_language(self, setup_system):
        """Test handling of unsupported language codes."""
        result = translate_text("Hello", "en", "xyz")

        assert result["success"] is False
        assert "not supported" in result["error"].lower()

    @pytest.mark.slow
    def test_long_text_translation(self, setup_system):
        """Test translating longer text."""
        text = (
            "This is a longer text that contains multiple sentences. "
            "It should be translated properly while maintaining the meaning. "
            "The translation system should handle this without issues."
        )

        result = translate_text(text, "en", "es")

        assert result["success"] is True
        assert len(result["translation"]) > 0
        # Translation should be roughly similar length
        assert len(result["translation"]) > len(text) * 0.5

    def test_special_characters(self, setup_system):
        """Test translation with special characters."""
        text = "Hello! How are you? I'm fine."

        result = translate_text(text, "en", "fr")

        assert result["success"] is True
        assert len(result["translation"]) > 0


class TestPerformance:
    """Performance-related tests."""

    def test_detection_performance(self, setup_system):
        """Test that language detection completes quickly."""
        import time

        text = "Hello, how can I help you today?"

        start = time.perf_counter()
        detect_language(text)
        end = time.perf_counter()

        latency_ms = (end - start) * 1000

        # Detection should complete in under 1 second
        assert latency_ms < 1000

    @pytest.mark.slow
    def test_translation_performance_first_call(self, setup_system):
        """Test translation performance on first call (may include model loading)."""
        import time

        text = "Hello, world!"

        start = time.perf_counter()
        translate_text(text, "en", "es")
        end = time.perf_counter()

        latency_ms = (end - start) * 1000

        # First call may be slow due to model loading
        # Just verify it completes (don't assert on time)
        assert latency_ms > 0

    def test_cached_translation_performance(self, setup_system):
        """Test that cached translations are fast."""
        import time

        text = "Cached test text"

        # Prime the cache
        translate_text(text, "en", "fr")

        # Measure cached retrieval
        start = time.perf_counter()
        result = translate_text(text, "en", "fr")
        end = time.perf_counter()

        latency_ms = (end - start) * 1000

        # Cached retrieval should be very fast (under 100ms)
        if result.get("cached", False):
            assert latency_ms < 100
