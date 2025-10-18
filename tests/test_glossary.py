"""Unit tests for glossary module."""
import json
import pytest
from pathlib import Path
from app.glossary import (
    load_glossary,
    get_glossary,
    apply_glossary,
    add_glossary_term,
    remove_glossary_term,
    save_glossary,
    _glossary
)


@pytest.fixture
def temp_glossary_file(tmp_path):
    """Create a temporary glossary file for testing."""
    glossary_data = {
        "pre": {
            "GPU": "Graphics Processing Unit",
            "API": "Application Programming Interface"
        },
        "post": {
            "GPU": "GPU（ジーピーユー）",
            "machine learning": "機械学習"
        }
    }
    file_path = tmp_path / "test_glossary.json"
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(glossary_data, f, ensure_ascii=False)
    return file_path


@pytest.fixture
def empty_glossary():
    """Reset glossary to empty state before each test."""
    global _glossary
    _glossary["pre"] = {}
    _glossary["post"] = {}
    yield
    _glossary["pre"] = {}
    _glossary["post"] = {}


class TestLoadGlossary:
    """Test cases for load_glossary function."""

    def test_load_valid_glossary(self, temp_glossary_file, empty_glossary):
        """Test loading a valid glossary file."""
        result = load_glossary(temp_glossary_file)

        assert result is True
        assert len(get_glossary("pre")) == 2
        assert len(get_glossary("post")) == 2

    def test_load_nonexistent_file(self, tmp_path, empty_glossary):
        """Test loading a nonexistent file."""
        result = load_glossary(tmp_path / "nonexistent.json")

        assert result is False
        assert len(get_glossary("pre")) == 0
        assert len(get_glossary("post")) == 0

    def test_load_invalid_json(self, tmp_path, empty_glossary):
        """Test loading an invalid JSON file."""
        file_path = tmp_path / "invalid.json"
        with open(file_path, "w") as f:
            f.write("{ invalid json }")

        result = load_glossary(file_path)

        assert result is False
        assert len(get_glossary("pre")) == 0

    def test_load_non_dict_json(self, tmp_path, empty_glossary):
        """Test loading JSON that is not a dictionary."""
        file_path = tmp_path / "array.json"
        with open(file_path, "w") as f:
            json.dump(["item1", "item2"], f)

        result = load_glossary(file_path)

        assert result is False


class TestGetGlossary:
    """Test cases for get_glossary function."""

    def test_get_pre_glossary(self, temp_glossary_file, empty_glossary):
        """Test getting pre-translation glossary."""
        load_glossary(temp_glossary_file)
        glossary = get_glossary("pre")

        assert "GPU" in glossary
        assert glossary["GPU"] == "Graphics Processing Unit"

    def test_get_post_glossary(self, temp_glossary_file, empty_glossary):
        """Test getting post-translation glossary."""
        load_glossary(temp_glossary_file)
        glossary = get_glossary("post")

        assert "GPU" in glossary
        assert glossary["GPU"] == "GPU（ジーピーユー）"

    def test_get_invalid_mode(self, empty_glossary):
        """Test getting glossary with invalid mode."""
        glossary = get_glossary("invalid")

        assert glossary == {}


class TestApplyGlossary:
    """Test cases for apply_glossary function."""

    def test_apply_pre_glossary(self, temp_glossary_file, empty_glossary):
        """Test applying pre-translation glossary."""
        load_glossary(temp_glossary_file)
        text = "The GPU is fast and the API is simple."
        result = apply_glossary(text, "pre")

        assert "Graphics Processing Unit" in result
        assert "Application Programming Interface" in result
        assert "GPU" not in result
        assert "API" not in result

    def test_apply_post_glossary(self, temp_glossary_file, empty_glossary):
        """Test applying post-translation glossary."""
        load_glossary(temp_glossary_file)
        text = "The GPU accelerates machine learning tasks."
        result = apply_glossary(text, "post")

        assert "GPU（ジーピーユー）" in result
        assert "機械学習" in result

    def test_apply_empty_text(self, temp_glossary_file, empty_glossary):
        """Test applying glossary to empty text."""
        load_glossary(temp_glossary_file)
        result = apply_glossary("", "pre")

        assert result == ""

    def test_apply_whitespace_text(self, temp_glossary_file, empty_glossary):
        """Test applying glossary to whitespace only."""
        load_glossary(temp_glossary_file)
        text = "   \n\t  "
        result = apply_glossary(text, "pre")

        assert result == text

    def test_apply_invalid_mode(self, temp_glossary_file, empty_glossary):
        """Test applying glossary with invalid mode."""
        load_glossary(temp_glossary_file)
        text = "The GPU is fast."
        result = apply_glossary(text, "invalid")

        assert result == text

    def test_apply_no_matches(self, temp_glossary_file, empty_glossary):
        """Test applying glossary with no matching terms."""
        load_glossary(temp_glossary_file)
        text = "This text has no matching terms."
        result = apply_glossary(text, "pre")

        assert result == text

    def test_word_boundary_matching(self, empty_glossary):
        """Test that glossary uses word boundary matching."""
        add_glossary_term("API", "Application Programming Interface", "pre")

        # Should replace "API" but not "APIARY"
        text = "The API and APIARY are different."
        result = apply_glossary(text, "pre")

        assert "Application Programming Interface" in result
        assert "APIARY" in result

    def test_case_sensitive_matching(self, empty_glossary):
        """Test that glossary matching is case-sensitive."""
        add_glossary_term("API", "Application Programming Interface", "pre")

        text = "The API and api are different."
        result = apply_glossary(text, "pre")

        # Only "API" should be replaced, not "api"
        assert "Application Programming Interface" in result
        assert "api" in result

    def test_longer_terms_replaced_first(self, empty_glossary):
        """Test that longer terms are replaced before shorter ones."""
        add_glossary_term("GPU", "Graphics Processing Unit", "pre")
        add_glossary_term("NVIDIA GPU", "NVIDIA Graphics Card", "pre")

        text = "The NVIDIA GPU is fast."
        result = apply_glossary(text, "pre")

        # "NVIDIA GPU" should be replaced as a whole, not just "GPU"
        assert "NVIDIA Graphics Card" in result
        assert "Graphics Processing Unit" not in result


class TestAddGlossaryTerm:
    """Test cases for add_glossary_term function."""

    def test_add_term(self, empty_glossary):
        """Test adding a term to glossary."""
        result = add_glossary_term("test", "replacement", "pre")

        assert result is True
        assert get_glossary("pre")["test"] == "replacement"

    def test_add_term_invalid_mode(self, empty_glossary):
        """Test adding term with invalid mode."""
        result = add_glossary_term("test", "replacement", "invalid")

        assert result is False

    def test_add_empty_term(self, empty_glossary):
        """Test adding empty term."""
        result = add_glossary_term("", "replacement", "pre")

        assert result is False

    def test_add_empty_replacement(self, empty_glossary):
        """Test adding term with empty replacement."""
        result = add_glossary_term("test", "", "pre")

        assert result is False


class TestRemoveGlossaryTerm:
    """Test cases for remove_glossary_term function."""

    def test_remove_existing_term(self, empty_glossary):
        """Test removing an existing term."""
        add_glossary_term("test", "replacement", "pre")
        result = remove_glossary_term("test", "pre")

        assert result is True
        assert "test" not in get_glossary("pre")

    def test_remove_nonexistent_term(self, empty_glossary):
        """Test removing a nonexistent term."""
        result = remove_glossary_term("nonexistent", "pre")

        assert result is False

    def test_remove_term_invalid_mode(self, empty_glossary):
        """Test removing term with invalid mode."""
        result = remove_glossary_term("test", "invalid")

        assert result is False


class TestSaveGlossary:
    """Test cases for save_glossary function."""

    def test_save_glossary(self, tmp_path, empty_glossary):
        """Test saving glossary to file."""
        add_glossary_term("test", "replacement", "pre")
        file_path = tmp_path / "saved_glossary.json"

        result = save_glossary(file_path)

        assert result is True
        assert file_path.exists()

        # Verify content
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["pre"]["test"] == "replacement"

    def test_save_with_unicode(self, tmp_path, empty_glossary):
        """Test saving glossary with Unicode characters."""
        add_glossary_term("GPU", "GPU（ジーピーユー）", "post")
        file_path = tmp_path / "unicode_glossary.json"

        result = save_glossary(file_path)

        assert result is True

        # Verify Unicode is preserved
        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data["post"]["GPU"] == "GPU（ジーピーユー）"
