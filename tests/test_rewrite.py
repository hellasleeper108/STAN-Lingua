"""Unit tests for rewrite module."""
import json
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock
from app.rewrite import (
    load_config,
    is_rewrite_enabled,
    should_rewrite_language,
    check_ollama_available,
    check_model_available,
    rewrite_text,
    create_rewrite_prompt,
    extract_rewritten_text,
    get_rewrite_stats,
    _config
)


@pytest.fixture
def temp_config_file(tmp_path, monkeypatch):
    """Create a temporary config file for testing."""
    global _config
    config_path = tmp_path / "test_config.json"

    # Patch the CONFIG_FILE in the rewrite module
    import app.rewrite as rewrite_module
    monkeypatch.setattr(rewrite_module, "CONFIG_FILE", config_path)

    # Reset global config
    rewrite_module._config = None

    yield config_path

    # Cleanup
    rewrite_module._config = None


@pytest.fixture
def config_enabled(temp_config_file):
    """Create a config with rewrite enabled."""
    config_data = {
        "rewrite": {
            "enabled": True,
            "ollama_url": "http://localhost:11434",
            "model": "phi3:mini",
            "timeout": 30,
            "languages": ["ja", "ko"],
            "tone": "polite"
        }
    }
    with open(temp_config_file, "w", encoding="utf-8") as f:
        json.dump(config_data, f)
    return temp_config_file


@pytest.fixture
def config_disabled(temp_config_file):
    """Create a config with rewrite disabled."""
    config_data = {
        "rewrite": {
            "enabled": False,
            "ollama_url": "http://localhost:11434",
            "model": "phi3:mini",
            "timeout": 30,
            "languages": ["ja", "ko"],
            "tone": "polite"
        }
    }
    with open(temp_config_file, "w", encoding="utf-8") as f:
        json.dump(config_data, f)
    return temp_config_file


class TestLoadConfig:
    """Test cases for load_config function."""

    def test_load_valid_config(self, config_enabled):
        """Test loading a valid config file."""
        config = load_config()

        assert config is not None
        assert "rewrite" in config
        assert config["rewrite"]["enabled"] is True

    def test_load_missing_config(self, temp_config_file):
        """Test loading when config file doesn't exist."""
        # Don't create the file
        config = load_config()

        assert config is not None
        assert "rewrite" in config
        assert config["rewrite"]["enabled"] is False

    def test_config_cached(self, config_enabled):
        """Test that config is cached."""
        config1 = load_config()
        config2 = load_config()

        assert config1 is config2


class TestIsRewriteEnabled:
    """Test cases for is_rewrite_enabled function."""

    def test_enabled(self, config_enabled):
        """Test when rewrite is enabled."""
        assert is_rewrite_enabled() is True

    def test_disabled(self, config_disabled):
        """Test when rewrite is disabled."""
        assert is_rewrite_enabled() is False


class TestShouldRewriteLanguage:
    """Test cases for should_rewrite_language function."""

    def test_japanese_enabled(self, config_enabled):
        """Test that Japanese is enabled by default."""
        assert should_rewrite_language("ja") is True

    def test_korean_enabled(self, config_enabled):
        """Test that Korean is enabled by default."""
        assert should_rewrite_language("ko") is True

    def test_english_not_enabled(self, config_enabled):
        """Test that English is not enabled."""
        assert should_rewrite_language("en") is False

    def test_spanish_not_enabled(self, config_enabled):
        """Test that Spanish is not enabled."""
        assert should_rewrite_language("es") is False


class TestCheckOllamaAvailable:
    """Test cases for check_ollama_available function."""

    @patch("app.rewrite.requests.get")
    def test_ollama_available(self, mock_get):
        """Test when Ollama is available."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_get.return_value = mock_response

        result = check_ollama_available("http://localhost:11434")

        assert result is True
        mock_get.assert_called_once()

    @patch("app.rewrite.requests.get")
    def test_ollama_unavailable(self, mock_get):
        """Test when Ollama is not available."""
        mock_get.side_effect = Exception("Connection refused")

        result = check_ollama_available("http://localhost:11434")

        assert result is False

    @patch("app.rewrite.requests.get")
    def test_ollama_wrong_status(self, mock_get):
        """Test when Ollama returns wrong status."""
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_get.return_value = mock_response

        result = check_ollama_available("http://localhost:11434")

        assert result is False


class TestCheckModelAvailable:
    """Test cases for check_model_available function."""

    @patch("app.rewrite.requests.get")
    def test_model_available(self, mock_get):
        """Test when model is available."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "models": [
                {"name": "phi3:mini"},
                {"name": "llama3:8b"}
            ]
        }
        mock_get.return_value = mock_response

        result = check_model_available("http://localhost:11434", "phi3:mini")

        assert result is True

    @patch("app.rewrite.requests.get")
    def test_model_not_available(self, mock_get):
        """Test when model is not available."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "models": [
                {"name": "llama3:8b"}
            ]
        }
        mock_get.return_value = mock_response

        result = check_model_available("http://localhost:11434", "phi3:mini")

        assert result is False

    @patch("app.rewrite.requests.get")
    def test_model_prefix_match(self, mock_get):
        """Test that model name prefix matching works."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "models": [
                {"name": "phi3:mini-4k"}
            ]
        }
        mock_get.return_value = mock_response

        result = check_model_available("http://localhost:11434", "phi3")

        assert result is True


class TestCreateRewritePrompt:
    """Test cases for create_rewrite_prompt function."""

    def test_japanese_prompt(self):
        """Test creating prompt for Japanese."""
        prompt = create_rewrite_prompt("こんにちは", "ja", "polite")

        assert "Japanese" in prompt
        assert "こんにちは" in prompt
        assert "polite" in prompt
        assert "敬語" in prompt

    def test_korean_prompt(self):
        """Test creating prompt for Korean."""
        prompt = create_rewrite_prompt("안녕하세요", "ko", "polite")

        assert "Korean" in prompt
        assert "안녕하세요" in prompt
        assert "polite" in prompt
        assert "존댓말" in prompt

    def test_default_prompt(self):
        """Test creating prompt for other languages."""
        prompt = create_rewrite_prompt("Hello", "en", "formal")

        assert "Hello" in prompt
        assert "formal" in prompt


class TestExtractRewrittenText:
    """Test cases for extract_rewritten_text function."""

    def test_extract_simple_text(self):
        """Test extracting simple text."""
        result = extract_rewritten_text("こんにちは")

        assert result == "こんにちは"

    def test_extract_quoted_text(self):
        """Test extracting text with quotes."""
        result = extract_rewritten_text('"こんにちは"')

        assert result == "こんにちは"

    def test_extract_multiline_text(self):
        """Test extracting first line from multiline text."""
        result = extract_rewritten_text("こんにちは\n\nExplanation here")

        assert result == "こんにちは"

    def test_extract_with_whitespace(self):
        """Test extracting text with whitespace."""
        result = extract_rewritten_text("  こんにちは  \n")

        assert result == "こんにちは"


class TestRewriteText:
    """Test cases for rewrite_text function."""

    def test_rewrite_disabled(self, config_disabled):
        """Test that rewrite is skipped when disabled."""
        text = "こんにちは"
        result = rewrite_text(text, "ja")

        assert result == text

    def test_rewrite_wrong_language(self, config_enabled):
        """Test that rewrite is skipped for non-configured languages."""
        text = "Hello"
        result = rewrite_text(text, "en")

        assert result == text

    @patch("app.rewrite.check_ollama_available")
    def test_rewrite_ollama_unavailable(self, mock_check, config_enabled):
        """Test that rewrite is skipped when Ollama is unavailable."""
        mock_check.return_value = False

        text = "こんにちは"
        result = rewrite_text(text, "ja")

        assert result == text

    @patch("app.rewrite.check_ollama_available")
    @patch("app.rewrite.check_model_available")
    def test_rewrite_model_unavailable(self, mock_model_check, mock_ollama_check, config_enabled):
        """Test that rewrite is skipped when model is unavailable."""
        mock_ollama_check.return_value = True
        mock_model_check.return_value = False

        text = "こんにちは"
        result = rewrite_text(text, "ja")

        assert result == text

    @patch("app.rewrite.check_ollama_available")
    @patch("app.rewrite.check_model_available")
    @patch("app.rewrite.requests.post")
    def test_rewrite_success(self, mock_post, mock_model_check, mock_ollama_check, config_enabled):
        """Test successful rewrite."""
        mock_ollama_check.return_value = True
        mock_model_check.return_value = True

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "response": "こんにちは、いかがお過ごしですか。"
        }
        mock_post.return_value = mock_response

        text = "こんにちは"
        result = rewrite_text(text, "ja")

        assert result != text
        assert "いかがお過ごしですか" in result

    @patch("app.rewrite.check_ollama_available")
    @patch("app.rewrite.check_model_available")
    @patch("app.rewrite.requests.post")
    def test_rewrite_timeout(self, mock_post, mock_model_check, mock_ollama_check, config_enabled):
        """Test rewrite with timeout."""
        mock_ollama_check.return_value = True
        mock_model_check.return_value = True
        mock_post.side_effect = Exception("Timeout")

        text = "こんにちは"
        result = rewrite_text(text, "ja")

        # Should return original text on timeout
        assert result == text

    @patch("app.rewrite.check_ollama_available")
    @patch("app.rewrite.check_model_available")
    @patch("app.rewrite.requests.post")
    def test_rewrite_empty_response(self, mock_post, mock_model_check, mock_ollama_check, config_enabled):
        """Test rewrite with empty response."""
        mock_ollama_check.return_value = True
        mock_model_check.return_value = True

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"response": ""}
        mock_post.return_value = mock_response

        text = "こんにちは"
        result = rewrite_text(text, "ja")

        # Should return original text
        assert result == text


class TestGetRewriteStats:
    """Test cases for get_rewrite_stats function."""

    @patch("app.rewrite.check_ollama_available")
    @patch("app.rewrite.check_model_available")
    def test_get_stats_enabled(self, mock_model_check, mock_ollama_check, config_enabled):
        """Test getting stats when enabled."""
        mock_ollama_check.return_value = True
        mock_model_check.return_value = True

        stats = get_rewrite_stats()

        assert stats["enabled"] is True
        assert stats["ollama_available"] is True
        assert stats["model_available"] is True
        assert "ja" in stats["languages"]

    def test_get_stats_disabled(self, config_disabled):
        """Test getting stats when disabled."""
        stats = get_rewrite_stats()

        assert stats["enabled"] is False
        assert stats["ollama_available"] is False
        assert stats["model_available"] is False
