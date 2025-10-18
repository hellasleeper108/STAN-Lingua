"""Text rewriting module using Ollama for tone adjustment."""
import json
import logging
import requests
from pathlib import Path
from typing import Optional

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
CONFIG_FILE = Path(__file__).parent.parent / "config.json"
_config: Optional[dict] = None

# Default Ollama settings
DEFAULT_OLLAMA_URL = "http://localhost:11434"
DEFAULT_MODEL = "phi3:mini"
DEFAULT_TIMEOUT = 30


def load_config() -> dict:
    """
    Load rewrite configuration from config.json.

    Returns:
        Configuration dictionary with rewrite settings
    """
    global _config

    if _config is not None:
        return _config

    try:
        if not CONFIG_FILE.exists():
            logger.warning(f"Config file not found at {CONFIG_FILE}, using defaults")
            _config = {
                "rewrite": {
                    "enabled": False,
                    "ollama_url": DEFAULT_OLLAMA_URL,
                    "model": DEFAULT_MODEL,
                    "timeout": DEFAULT_TIMEOUT,
                    "languages": ["ja", "ko"],
                    "tone": "polite"
                }
            }
            return _config

        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        _config = data
        logger.info(f"Rewrite config loaded: enabled={_config.get('rewrite', {}).get('enabled', False)}")
        return _config

    except Exception as e:
        logger.error(f"Failed to load config: {e}")
        _config = {
            "rewrite": {
                "enabled": False,
                "ollama_url": DEFAULT_OLLAMA_URL,
                "model": DEFAULT_MODEL,
                "timeout": DEFAULT_TIMEOUT,
                "languages": ["ja", "ko"],
                "tone": "polite"
            }
        }
        return _config


def is_rewrite_enabled() -> bool:
    """
    Check if rewrite is enabled in configuration.

    Returns:
        True if rewrite is enabled, False otherwise
    """
    config = load_config()
    return config.get("rewrite", {}).get("enabled", False)


def should_rewrite_language(target_lang: str) -> bool:
    """
    Check if rewriting is enabled for the target language.

    Args:
        target_lang: ISO 639-1 language code

    Returns:
        True if rewriting is enabled for this language
    """
    config = load_config()
    enabled_languages = config.get("rewrite", {}).get("languages", ["ja", "ko"])
    return target_lang in enabled_languages


def check_ollama_available(ollama_url: str) -> bool:
    """
    Check if Ollama is available and running.

    Args:
        ollama_url: Ollama API base URL

    Returns:
        True if Ollama is available, False otherwise
    """
    try:
        response = requests.get(f"{ollama_url}/api/tags", timeout=5)
        return response.status_code == 200
    except Exception as e:
        logger.debug(f"Ollama not available: {e}")
        return False


def check_model_available(ollama_url: str, model_name: str) -> bool:
    """
    Check if a specific model is available in Ollama.

    Args:
        ollama_url: Ollama API base URL
        model_name: Name of the model to check

    Returns:
        True if model is available, False otherwise
    """
    try:
        response = requests.get(f"{ollama_url}/api/tags", timeout=5)
        if response.status_code != 200:
            return False

        data = response.json()
        models = data.get("models", [])

        # Check if model exists (handle both "model:tag" and "model" formats)
        for model in models:
            model_full_name = model.get("name", "")
            if model_full_name.startswith(model_name) or model_full_name == model_name:
                return True

        return False

    except Exception as e:
        logger.debug(f"Failed to check model availability: {e}")
        return False


def rewrite_text(text: str, target_lang: str) -> str:
    """
    Rewrite text to adjust tone using a local LLM via Ollama.

    Primarily used for adjusting politeness levels in Japanese and Korean.

    Args:
        text: The text to rewrite
        target_lang: ISO 639-1 target language code

    Returns:
        Rewritten text if successful, original text otherwise
    """
    # Check if rewrite is enabled
    if not is_rewrite_enabled():
        logger.debug("Rewrite is disabled in config")
        return text

    # Check if this language should be rewritten
    if not should_rewrite_language(target_lang):
        logger.debug(f"Rewrite not enabled for language: {target_lang}")
        return text

    # Load configuration
    config = load_config()
    rewrite_config = config.get("rewrite", {})

    ollama_url = rewrite_config.get("ollama_url", DEFAULT_OLLAMA_URL)
    model_name = rewrite_config.get("model", DEFAULT_MODEL)
    timeout = rewrite_config.get("timeout", DEFAULT_TIMEOUT)
    tone = rewrite_config.get("tone", "polite")

    # Check if Ollama is available
    if not check_ollama_available(ollama_url):
        logger.warning("Ollama is not available, skipping rewrite")
        return text

    # Check if model is available
    if not check_model_available(ollama_url, model_name):
        logger.warning(f"Model '{model_name}' not available in Ollama, skipping rewrite")
        return text

    try:
        # Create prompt based on language
        prompt = create_rewrite_prompt(text, target_lang, tone)

        logger.info(f"Rewriting text for {target_lang} using {model_name}")

        # Call Ollama API
        response = requests.post(
            f"{ollama_url}/api/generate",
            json={
                "model": model_name,
                "prompt": prompt,
                "stream": False,
                "options": {
                    "temperature": 0.3,  # Lower temperature for more consistent results
                    "top_p": 0.9,
                }
            },
            timeout=timeout
        )

        if response.status_code != 200:
            logger.error(f"Ollama API error: {response.status_code}")
            return text

        result = response.json()
        rewritten_text = result.get("response", "").strip()

        if not rewritten_text:
            logger.warning("Empty response from Ollama")
            return text

        # Extract just the rewritten text (remove any explanation)
        rewritten_text = extract_rewritten_text(rewritten_text)

        logger.info(f"Rewrite successful: '{text[:30]}...' -> '{rewritten_text[:30]}...'")
        return rewritten_text

    except requests.Timeout:
        logger.warning(f"Ollama request timed out after {timeout}s, skipping rewrite")
        return text

    except Exception as e:
        logger.error(f"Rewrite error: {e}")
        return text


def create_rewrite_prompt(text: str, target_lang: str, tone: str) -> str:
    """
    Create a prompt for the LLM to rewrite text.

    Args:
        text: Text to rewrite
        target_lang: Target language code
        tone: Desired tone (e.g., "polite", "casual", "formal")

    Returns:
        Formatted prompt for the LLM
    """
    prompts = {
        "ja": f"""You are a Japanese language expert. Adjust the following Japanese text to be more {tone} and natural.

Original text: {text}

Instructions:
1. Make the text more {tone} and appropriate for business/formal communication
2. Use appropriate honorifics (敬語) if needed
3. Ensure natural Japanese phrasing
4. Only output the rewritten Japanese text, no explanations

Rewritten text:""",

        "ko": f"""You are a Korean language expert. Adjust the following Korean text to be more {tone} and natural.

Original text: {text}

Instructions:
1. Make the text more {tone} and appropriate for formal communication
2. Use appropriate honorifics (존댓말) if needed
3. Ensure natural Korean phrasing
4. Only output the rewritten Korean text, no explanations

Rewritten text:""",
    }

    # Default prompt for other languages
    default_prompt = f"""Adjust the following text to be more {tone} and natural in {target_lang}.

Original text: {text}

Instructions:
1. Make the text more {tone}
2. Ensure natural phrasing
3. Only output the rewritten text, no explanations

Rewritten text:"""

    return prompts.get(target_lang, default_prompt)


def extract_rewritten_text(response: str) -> str:
    """
    Extract the rewritten text from LLM response.

    Some models may add explanations or formatting, this extracts just the text.

    Args:
        response: Raw response from LLM

    Returns:
        Cleaned rewritten text
    """
    # Remove common prefixes
    response = response.strip()

    # Remove quotes if present
    if response.startswith('"') and response.endswith('"'):
        response = response[1:-1]
    if response.startswith("'") and response.endswith("'"):
        response = response[1:-1]

    # If response contains multiple lines, take the first non-empty one
    lines = [line.strip() for line in response.split('\n') if line.strip()]
    if lines:
        return lines[0]

    return response


def get_rewrite_stats() -> dict:
    """
    Get rewrite configuration and status.

    Returns:
        Dictionary with rewrite status information
    """
    config = load_config()
    rewrite_config = config.get("rewrite", {})

    enabled = rewrite_config.get("enabled", False)
    ollama_url = rewrite_config.get("ollama_url", DEFAULT_OLLAMA_URL)
    model_name = rewrite_config.get("model", DEFAULT_MODEL)

    ollama_available = False
    model_available = False

    if enabled:
        ollama_available = check_ollama_available(ollama_url)
        if ollama_available:
            model_available = check_model_available(ollama_url, model_name)

    return {
        "enabled": enabled,
        "ollama_url": ollama_url,
        "model": model_name,
        "ollama_available": ollama_available,
        "model_available": model_available,
        "languages": rewrite_config.get("languages", []),
        "tone": rewrite_config.get("tone", "polite")
    }
