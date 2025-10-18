"""Language detection module using pycld3."""
import gcld3


def detect_language(text: str) -> tuple[str, float]:
    """
    Detect the language of the given text.

    Args:
        text: The text to detect the language of

    Returns:
        A tuple containing:
        - language_code: ISO 639-1 language code (e.g., 'en', 'es', 'fr')
        - confidence: Confidence score between 0.0 and 1.0

    Example:
        >>> detect_language("Hello, how are you?")
        ('en', 0.99)
    """
    if not text or not text.strip():
        return ("unknown", 0.0)

    detector = gcld3.NNetLanguageIdentifier(min_num_bytes=0, max_num_bytes=1000)
    result = detector.FindLanguage(text)

    # pycld3 returns language code and probability
    # Convert to ISO 639-1 format if needed
    language_code = result.language if result.language else "unknown"
    confidence = result.probability if result.probability else 0.0

    # Handle the case where language is not reliable
    if not result.is_reliable:
        confidence = min(confidence, 0.5)

    return (language_code, round(confidence, 2))
