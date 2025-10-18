"""Unit tests for language detection module."""
import pytest
from app.detect import detect_language


class TestDetectLanguage:
    """Test cases for detect_language function."""

    def test_detect_english(self):
        """Test detection of English text."""
        text = "Hello, how are you today? This is a test in English."
        language_code, confidence = detect_language(text)

        assert language_code == "en"
        assert confidence > 0.9

    def test_detect_spanish(self):
        """Test detection of Spanish text."""
        text = "Hola, ¿cómo estás? Este es un texto en español."
        language_code, confidence = detect_language(text)

        assert language_code == "es"
        assert confidence > 0.9

    def test_detect_french(self):
        """Test detection of French text."""
        text = "Bonjour, comment allez-vous? Ceci est un texte en français."
        language_code, confidence = detect_language(text)

        assert language_code == "fr"
        assert confidence > 0.9

    def test_detect_german(self):
        """Test detection of German text."""
        text = "Guten Tag, wie geht es Ihnen? Dies ist ein Text auf Deutsch."
        language_code, confidence = detect_language(text)

        assert language_code == "de"
        assert confidence > 0.9

    def test_detect_empty_string(self):
        """Test detection with empty string."""
        language_code, confidence = detect_language("")

        assert language_code == "unknown"
        assert confidence == 0.0

    def test_detect_whitespace_only(self):
        """Test detection with whitespace only."""
        language_code, confidence = detect_language("   \n\t  ")

        assert language_code == "unknown"
        assert confidence == 0.0

    def test_detect_short_text(self):
        """Test detection with very short text."""
        text = "Hi"
        language_code, confidence = detect_language(text)

        # Short text should still return a result
        assert isinstance(language_code, str)
        assert isinstance(confidence, float)
        assert 0.0 <= confidence <= 1.0

    def test_confidence_range(self):
        """Test that confidence is always between 0 and 1."""
        texts = [
            "Hello world",
            "Bonjour le monde",
            "Hola mundo",
            "123 456 789",
        ]

        for text in texts:
            _, confidence = detect_language(text)
            assert 0.0 <= confidence <= 1.0

    def test_return_type(self):
        """Test that function returns correct types."""
        language_code, confidence = detect_language("Test text")

        assert isinstance(language_code, str)
        assert isinstance(confidence, float)

    def test_detect_mixed_numbers_and_text(self):
        """Test detection with mixed numbers and text."""
        text = "The year 2024 is here and we have 100 days left."
        language_code, confidence = detect_language(text)

        assert language_code == "en"
        assert confidence > 0.8
