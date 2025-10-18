"""Translation module using Hugging Face Transformers NLLB model."""
import logging
from typing import Optional
from transformers import pipeline
from app.glossary import apply_glossary
from app.cache import get_cached_translation, store_translation
from app.rewrite import rewrite_text

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global cache for the translation pipeline
_translation_pipeline: Optional[pipeline] = None

# NLLB-200 model identifier
MODEL_NAME = "facebook/nllb-200-distilled-600M"

# Mapping from ISO 639-1 codes to NLLB-200 language codes
# NLLB uses extended codes like "eng_Latn" for English
LANG_CODE_MAP = {
    "en": "eng_Latn",
    "es": "spa_Latn",
    "fr": "fra_Latn",
    "de": "deu_Latn",
    "it": "ita_Latn",
    "pt": "por_Latn",
    "nl": "nld_Latn",
    "ru": "rus_Cyrl",
    "zh": "zho_Hans",
    "ja": "jpn_Jpan",
    "ko": "kor_Hang",
    "ar": "arb_Arab",
    "hi": "hin_Deva",
    "tr": "tur_Latn",
    "pl": "pol_Latn",
    "uk": "ukr_Cyrl",
    "vi": "vie_Latn",
    "th": "tha_Thai",
    "cs": "ces_Latn",
    "ro": "ron_Latn",
    "sv": "swe_Latn",
    "el": "ell_Grek",
    "he": "heb_Hebr",
    "fa": "pes_Arab",
    "id": "ind_Latn",
    "ms": "zsm_Latn",
    "bn": "ben_Beng",
}


def get_translation_pipeline():
    """
    Get or create the translation pipeline.

    The pipeline is cached globally to avoid reloading the model.
    The model will be automatically downloaded if not present.

    Returns:
        The translation pipeline instance

    Raises:
        Exception: If the model fails to load
    """
    global _translation_pipeline

    if _translation_pipeline is None:
        try:
            logger.info(f"Loading translation model: {MODEL_NAME}")
            logger.info("This may take a few minutes on first run...")

            _translation_pipeline = pipeline(
                "translation",
                model=MODEL_NAME,
                device=-1,  # Use CPU (-1) or 0 for GPU
            )

            logger.info("Translation model loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load translation model: {e}")
            raise Exception(f"Failed to load translation model: {e}")

    return _translation_pipeline


def convert_lang_code(lang_code: str) -> str:
    """
    Convert ISO 639-1 language code to NLLB-200 format.

    Args:
        lang_code: ISO 639-1 code (e.g., 'en', 'es')

    Returns:
        NLLB-200 language code (e.g., 'eng_Latn', 'spa_Latn')

    Raises:
        ValueError: If language code is not supported
    """
    if lang_code not in LANG_CODE_MAP:
        raise ValueError(
            f"Language code '{lang_code}' is not supported. "
            f"Supported codes: {', '.join(sorted(LANG_CODE_MAP.keys()))}"
        )
    return LANG_CODE_MAP[lang_code]


def translate_text(text: str, source_lang: str, target_lang: str) -> dict:
    """
    Translate text from source language to target language.

    Args:
        text: The text to translate
        source_lang: ISO 639-1 source language code (e.g., 'en')
        target_lang: ISO 639-1 target language code (e.g., 'es')

    Returns:
        Dictionary containing:
        - translation: The translated text
        - source_lang: The source language code
        - target_lang: The target language code
        - model: The model name used
        - success: Boolean indicating success
        - error: Error message if failed (optional)

    Example:
        >>> translate_text("Hello, world!", "en", "es")
        {
            "translation": "¡Hola, mundo!",
            "source_lang": "en",
            "target_lang": "es",
            "model": "facebook/nllb-200-distilled-600M",
            "success": True
        }
    """
    # Input validation
    if not text or not text.strip():
        return {
            "translation": "",
            "source_lang": source_lang,
            "target_lang": target_lang,
            "model": MODEL_NAME,
            "success": False,
            "error": "Empty text provided"
        }

    try:
        # Convert language codes to NLLB format
        src_code = convert_lang_code(source_lang)
        tgt_code = convert_lang_code(target_lang)

        logger.info(f"Translating from {source_lang} ({src_code}) to {target_lang} ({tgt_code})")

        # Check cache first
        cached_result = get_cached_translation(source_lang, target_lang, text)
        if cached_result is not None:
            return {
                "translation": cached_result,
                "source_lang": source_lang,
                "target_lang": target_lang,
                "model": MODEL_NAME,
                "success": True,
                "cached": True
            }

        # Apply pre-translation glossary
        text_with_pre_glossary = apply_glossary(text, "pre")
        if text_with_pre_glossary != text:
            logger.info(f"Pre-translation glossary applied")

        # Get the cached pipeline
        translator = get_translation_pipeline()

        # Perform translation
        result = translator(
            text_with_pre_glossary,
            src_lang=src_code,
            tgt_lang=tgt_code,
            max_length=512
        )

        translated_text = result[0]["translation_text"]

        # Apply post-translation glossary
        final_translation = apply_glossary(translated_text, "post")
        if final_translation != translated_text:
            logger.info(f"Post-translation glossary applied")

        # Apply tone rewriting if enabled
        rewritten_translation = rewrite_text(final_translation, target_lang)
        if rewritten_translation != final_translation:
            logger.info(f"Text rewritten for politeness/tone adjustment")
            final_translation = rewritten_translation

        logger.info(f"Translation successful: {text[:50]}... -> {final_translation[:50]}...")

        # Store in cache
        store_translation(source_lang, target_lang, text, final_translation)

        return {
            "translation": final_translation,
            "source_lang": source_lang,
            "target_lang": target_lang,
            "model": MODEL_NAME,
            "success": True,
            "cached": False
        }

    except ValueError as e:
        # Language code not supported
        logger.error(f"Language code error: {e}")
        return {
            "translation": "",
            "source_lang": source_lang,
            "target_lang": target_lang,
            "model": MODEL_NAME,
            "success": False,
            "error": str(e)
        }

    except Exception as e:
        # Model loading or translation error
        logger.error(f"Translation error: {e}")
        return {
            "translation": "",
            "source_lang": source_lang,
            "target_lang": target_lang,
            "model": MODEL_NAME,
            "success": False,
            "error": f"Translation failed: {str(e)}"
        }
