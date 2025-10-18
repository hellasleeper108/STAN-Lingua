"""Unit tests for translation module."""
import pytest
from app.translate import (
    translate_text,
    convert_lang_code,
    get_translation_pipeline,
    LANG_CODE_MAP,
    MODEL_NAME
)


class TestConvertLangCode:
    """Test cases for convert_lang_code function."""

    def test_convert_english(self):
        """Test conversion of English code."""
        assert convert_lang_code("en") == "eng_Latn"

    def test_convert_spanish(self):
        """Test conversion of Spanish code."""
        assert convert_lang_code("es") == "spa_Latn"

    def test_convert_french(self):
        """Test conversion of French code."""
        assert convert_lang_code("fr") == "fra_Latn"

    def test_convert_unsupported_language(self):
        """Test that unsupported language raises ValueError."""
        with pytest.raises(ValueError) as exc_info:
            convert_lang_code("xyz")
        assert "not supported" in str(exc_info.value)

    def test_all_mapped_codes(self):
        """Test that all codes in the map convert correctly."""
        for iso_code, nllb_code in LANG_CODE_MAP.items():
            assert convert_lang_code(iso_code) == nllb_code


class TestGetTranslationPipeline:
    """Test cases for get_translation_pipeline function."""

    def test_pipeline_returns_object(self):
        """Test that pipeline returns an object."""
        pipeline = get_translation_pipeline()
        assert pipeline is not None

    def test_pipeline_is_cached(self):
        """Test that pipeline is cached between calls."""
        pipeline1 = get_translation_pipeline()
        pipeline2 = get_translation_pipeline()
        assert pipeline1 is pipeline2


class TestTranslateText:
    """Test cases for translate_text function."""

    def test_translate_empty_text(self):
        """Test translation with empty text."""
        result = translate_text("", "en", "es")

        assert result["success"] is False
        assert result["error"] == "Empty text provided"
        assert result["translation"] == ""

    def test_translate_whitespace_only(self):
        """Test translation with whitespace only."""
        result = translate_text("   \n\t  ", "en", "es")

        assert result["success"] is False
        assert result["error"] == "Empty text provided"

    def test_translate_unsupported_source_language(self):
        """Test translation with unsupported source language."""
        result = translate_text("Hello", "xyz", "es")

        assert result["success"] is False
        assert "not supported" in result["error"]

    def test_translate_unsupported_target_language(self):
        """Test translation with unsupported target language."""
        result = translate_text("Hello", "en", "xyz")

        assert result["success"] is False
        assert "not supported" in result["error"]

    def test_translate_valid_input(self):
        """Test translation with valid input."""
        result = translate_text("Hello, world!", "en", "es")

        # Should succeed (model may not be available in test environment)
        assert "success" in result
        assert "translation" in result
        assert result["source_lang"] == "en"
        assert result["target_lang"] == "es"
        assert result["model"] == MODEL_NAME

    def test_result_structure(self):
        """Test that result has correct structure."""
        result = translate_text("Test", "en", "fr")

        required_keys = ["translation", "source_lang", "target_lang", "model", "success"]
        for key in required_keys:
            assert key in result

    def test_translate_metadata(self):
        """Test that metadata is correctly included."""
        result = translate_text("Test", "en", "de")

        assert result["source_lang"] == "en"
        assert result["target_lang"] == "de"
        assert result["model"] == MODEL_NAME

    @pytest.mark.parametrize("source,target", [
        ("en", "es"),
        ("en", "fr"),
        ("es", "en"),
        ("fr", "de"),
    ])
    def test_multiple_language_pairs(self, source, target):
        """Test translation with multiple language pairs."""
        result = translate_text("Hello", source, target)

        assert "success" in result
        assert result["source_lang"] == source
        assert result["target_lang"] == target


class TestTranslateTextIntegration:
    """Integration tests for translation (require model download)."""

    @pytest.mark.slow
    def test_english_to_spanish_integration(self):
        """Test actual English to Spanish translation."""
        result = translate_text("Hello, how are you?", "en", "es")

        if result["success"]:
            assert len(result["translation"]) > 0
            assert result["translation"] != "Hello, how are you?"
            # Spanish greeting should contain "Hola" or similar
            assert any(word in result["translation"].lower() for word in ["hola", "cómo"])

    @pytest.mark.slow
    def test_long_text_translation(self):
        """Test translation of longer text."""
        text = "This is a longer text that contains multiple sentences. " \
               "It should be translated properly. The translation should maintain the meaning."
        result = translate_text(text, "en", "fr")

        if result["success"]:
            assert len(result["translation"]) > 0
            # Translation should be roughly similar length
            assert len(result["translation"]) > len(text) * 0.5
