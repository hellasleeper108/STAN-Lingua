"""Glossary management for term replacement in translations."""
import json
import logging
import re
from pathlib import Path
from typing import Dict, Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global glossary storage
_glossary: Dict[str, Dict[str, str]] = {
    "pre": {},
    "post": {}
}

# Path to glossary file
GLOSSARY_FILE = Path(__file__).parent.parent / "glossary.json"


def load_glossary(file_path: Optional[Path] = None) -> bool:
    """
    Load glossary from JSON file at startup.

    The glossary JSON should have this structure:
    {
        "pre": {
            "term1": "replacement1",
            "term2": "replacement2"
        },
        "post": {
            "term3": "replacement3",
            "term4": "replacement4"
        }
    }

    Args:
        file_path: Path to glossary JSON file (default: glossary.json in project root)

    Returns:
        True if glossary loaded successfully, False otherwise
    """
    global _glossary

    if file_path is None:
        file_path = GLOSSARY_FILE

    try:
        if not file_path.exists():
            logger.warning(f"Glossary file not found at {file_path}, using empty glossary")
            _glossary = {"pre": {}, "post": {}}
            return False

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # Validate structure
        if not isinstance(data, dict):
            logger.error("Glossary must be a JSON object")
            _glossary = {"pre": {}, "post": {}}
            return False

        # Extract pre and post glossaries
        _glossary["pre"] = data.get("pre", {})
        _glossary["post"] = data.get("post", {})

        logger.info(
            f"Glossary loaded: {len(_glossary['pre'])} pre-translation terms, "
            f"{len(_glossary['post'])} post-translation terms"
        )
        return True

    except json.JSONDecodeError as e:
        logger.error(f"Failed to parse glossary JSON: {e}")
        _glossary = {"pre": {}, "post": {}}
        return False

    except Exception as e:
        logger.error(f"Failed to load glossary: {e}")
        _glossary = {"pre": {}, "post": {}}
        return False


def get_glossary(mode: str) -> Dict[str, str]:
    """
    Get the glossary for a specific mode.

    Args:
        mode: Either "pre" or "post"

    Returns:
        Dictionary of term replacements for the specified mode
    """
    if mode not in ["pre", "post"]:
        logger.warning(f"Invalid glossary mode: {mode}, returning empty dict")
        return {}

    return _glossary.get(mode, {})


def apply_glossary(text: str, mode: str) -> str:
    """
    Apply glossary term replacements to text.

    Args:
        text: The text to process
        mode: Either "pre" (before translation) or "post" (after translation)

    Returns:
        Text with glossary terms replaced

    Example:
        >>> # With glossary: {"pre": {"GPU": "GPU（ジーピーユー）"}}
        >>> apply_glossary("The GPU is fast", "pre")
        "The GPU（ジーピーユー） is fast"
    """
    if not text or not text.strip():
        return text

    if mode not in ["pre", "post"]:
        logger.warning(f"Invalid glossary mode: {mode}, returning original text")
        return text

    glossary = _glossary.get(mode, {})

    if not glossary:
        return text

    result = text

    # Sort terms by length (descending) to replace longer terms first
    # This prevents partial replacements (e.g., "GPU" before "NVIDIA GPU")
    sorted_terms = sorted(glossary.keys(), key=len, reverse=True)

    for term in sorted_terms:
        replacement = glossary[term]

        # Use word boundary matching for better accuracy
        # \b ensures we match whole words, not parts of words
        # Case-sensitive by default
        pattern = r'\b' + re.escape(term) + r'\b'

        result = re.sub(pattern, replacement, result)

    if result != text:
        logger.debug(f"Glossary applied ({mode}): '{text[:50]}...' -> '{result[:50]}...'")

    return result


def add_glossary_term(term: str, replacement: str, mode: str) -> bool:
    """
    Add a term to the glossary at runtime.

    Args:
        term: The term to replace
        replacement: The replacement text
        mode: Either "pre" or "post"

    Returns:
        True if term was added successfully, False otherwise
    """
    if mode not in ["pre", "post"]:
        logger.error(f"Invalid glossary mode: {mode}")
        return False

    if not term or not replacement:
        logger.error("Term and replacement cannot be empty")
        return False

    _glossary[mode][term] = replacement
    logger.info(f"Added glossary term ({mode}): {term} -> {replacement}")
    return True


def remove_glossary_term(term: str, mode: str) -> bool:
    """
    Remove a term from the glossary.

    Args:
        term: The term to remove
        mode: Either "pre" or "post"

    Returns:
        True if term was removed, False if not found
    """
    if mode not in ["pre", "post"]:
        logger.error(f"Invalid glossary mode: {mode}")
        return False

    if term in _glossary[mode]:
        del _glossary[mode][term]
        logger.info(f"Removed glossary term ({mode}): {term}")
        return True

    return False


def save_glossary(file_path: Optional[Path] = None) -> bool:
    """
    Save current glossary to JSON file.

    Args:
        file_path: Path to save glossary JSON file (default: glossary.json)

    Returns:
        True if saved successfully, False otherwise
    """
    if file_path is None:
        file_path = GLOSSARY_FILE

    try:
        with open(file_path, "w", encoding="utf-8") as f:
            json.dump(_glossary, f, ensure_ascii=False, indent=2)

        logger.info(f"Glossary saved to {file_path}")
        return True

    except Exception as e:
        logger.error(f"Failed to save glossary: {e}")
        return False
