from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import Optional
from app.translate import translate_text
from app.glossary import load_glossary
from app.cache import init_cache, get_cache_stats
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="STAN-Lingua", version="0.1.0")


@app.on_event("startup")
async def startup_event():
    """Initialize cache and load glossary on application startup."""
    logger.info("Initializing translation cache...")
    init_cache()

    logger.info("Loading glossary...")
    load_glossary()

    # Log cache stats
    stats = get_cache_stats()
    logger.info(
        f"Cache initialized: {stats['total_entries']} entries, "
        f"{stats['total_hits']} total hits, "
        f"{stats['language_pairs']} language pairs"
    )

    logger.info("Application startup complete")


class TranslationRequest(BaseModel):
    text: str
    source: str
    target: str


class TranslationResponse(BaseModel):
    translation: str
    source_lang: str
    target_lang: str
    model: str
    cached: Optional[bool] = False


@app.get("/")
async def root():
    return {"message": "Welcome to STAN-Lingua translation service"}


@app.post("/translate", response_model=TranslationResponse)
async def translate(request: TranslationRequest):
    """
    Translate text from source language to target language.

    Args:
        request: TranslationRequest containing text, source, and target language codes

    Returns:
        TranslationResponse with the translated text and metadata

    Raises:
        HTTPException: If translation fails
    """
    result = translate_text(request.text, request.source, request.target)

    if not result["success"]:
        raise HTTPException(
            status_code=400,
            detail=result.get("error", "Translation failed")
        )

    return TranslationResponse(
        translation=result["translation"],
        source_lang=result["source_lang"],
        target_lang=result["target_lang"],
        model=result["model"],
        cached=result.get("cached", False)
    )
