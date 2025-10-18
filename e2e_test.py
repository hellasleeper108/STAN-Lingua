#!/usr/bin/env python3
"""
End-to-end test for STAN-Lingua translation service.

Tests round-trip translation: English -> Japanese -> English
Measures latency and language detection confidence.
Outputs results as JSON to console.
"""
import sys
import json
import time
from pathlib import Path

# Add app to path
sys.path.insert(0, str(Path(__file__).parent))

from app.detect import detect_language
from app.translate import translate_text
from app.cache import init_cache, get_cache_stats
from app.glossary import load_glossary


def measure_latency(func, *args, **kwargs):
    """
    Measure function execution time.

    Args:
        func: Function to measure
        *args: Function arguments
        **kwargs: Function keyword arguments

    Returns:
        Tuple of (result, latency_ms)
    """
    start_time = time.perf_counter()
    result = func(*args, **kwargs)
    end_time = time.perf_counter()
    latency_ms = (end_time - start_time) * 1000
    return result, latency_ms


def run_e2e_test():
    """
    Run end-to-end translation test.

    Returns:
        Dictionary with test results
    """
    print("=" * 70)
    print("STAN-Lingua End-to-End Test")
    print("=" * 70)
    print()

    # Initialize system
    print("Initializing system...")
    init_cache()
    load_glossary()
    print("✓ System initialized")
    print()

    # Test configuration
    test_text = "Hello, how can I help you today?"
    source_lang = "en"
    intermediate_lang = "ja"

    results = {
        "test_name": "Round-trip Translation Test",
        "original_text": test_text,
        "source_language": source_lang,
        "intermediate_language": intermediate_lang,
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "steps": []
    }

    # Step 1: Detect source language
    print(f"Step 1: Detecting language of: '{test_text}'")
    detected_lang, detect_latency_ms = measure_latency(detect_language, test_text)
    lang_code, confidence = detected_lang

    step1_result = {
        "step": 1,
        "description": "Language Detection",
        "input": test_text,
        "detected_language": lang_code,
        "confidence": confidence,
        "expected_language": source_lang,
        "correct": lang_code == source_lang,
        "latency_ms": round(detect_latency_ms, 2)
    }
    results["steps"].append(step1_result)

    print(f"  Detected: {lang_code} (confidence: {confidence})")
    print(f"  Latency: {detect_latency_ms:.2f}ms")
    print(f"  ✓ Detection {'PASSED' if lang_code == source_lang else 'FAILED'}")
    print()

    # Step 2: Translate English to Japanese
    print(f"Step 2: Translating {source_lang} -> {intermediate_lang}")
    translate_result, translate1_latency_ms = measure_latency(
        translate_text,
        test_text,
        source_lang,
        intermediate_lang
    )

    if not translate_result["success"]:
        print(f"  ✗ Translation FAILED: {translate_result.get('error', 'Unknown error')}")
        results["error"] = translate_result.get("error")
        results["success"] = False
        return results

    japanese_text = translate_result["translation"]

    step2_result = {
        "step": 2,
        "description": f"Translation: {source_lang} -> {intermediate_lang}",
        "input": test_text,
        "output": japanese_text,
        "model": translate_result["model"],
        "cached": translate_result.get("cached", False),
        "latency_ms": round(translate1_latency_ms, 2)
    }
    results["steps"].append(step2_result)

    print(f"  Original: {test_text}")
    print(f"  Japanese: {japanese_text}")
    print(f"  Model: {translate_result['model']}")
    print(f"  Cached: {translate_result.get('cached', False)}")
    print(f"  Latency: {translate1_latency_ms:.2f}ms")
    print(f"  ✓ Translation successful")
    print()

    # Step 3: Detect Japanese language
    print(f"Step 3: Verifying Japanese detection")
    detected_ja, detect_ja_latency_ms = measure_latency(detect_language, japanese_text)
    ja_lang_code, ja_confidence = detected_ja

    step3_result = {
        "step": 3,
        "description": "Verify Japanese Detection",
        "input": japanese_text,
        "detected_language": ja_lang_code,
        "confidence": ja_confidence,
        "expected_language": intermediate_lang,
        "correct": ja_lang_code == intermediate_lang,
        "latency_ms": round(detect_ja_latency_ms, 2)
    }
    results["steps"].append(step3_result)

    print(f"  Detected: {ja_lang_code} (confidence: {ja_confidence})")
    print(f"  Latency: {detect_ja_latency_ms:.2f}ms")
    print(f"  ✓ Detection {'PASSED' if ja_lang_code == intermediate_lang else 'FAILED'}")
    print()

    # Step 4: Translate Japanese back to English
    print(f"Step 4: Translating {intermediate_lang} -> {source_lang} (back-translation)")
    translate_back_result, translate2_latency_ms = measure_latency(
        translate_text,
        japanese_text,
        intermediate_lang,
        source_lang
    )

    if not translate_back_result["success"]:
        print(f"  ✗ Back-translation FAILED: {translate_back_result.get('error', 'Unknown error')}")
        results["error"] = translate_back_result.get("error")
        results["success"] = False
        return results

    back_translated_text = translate_back_result["translation"]

    step4_result = {
        "step": 4,
        "description": f"Back-translation: {intermediate_lang} -> {source_lang}",
        "input": japanese_text,
        "output": back_translated_text,
        "model": translate_back_result["model"],
        "cached": translate_back_result.get("cached", False),
        "latency_ms": round(translate2_latency_ms, 2)
    }
    results["steps"].append(step4_result)

    print(f"  Japanese: {japanese_text}")
    print(f"  Back to English: {back_translated_text}")
    print(f"  Model: {translate_back_result['model']}")
    print(f"  Cached: {translate_back_result.get('cached', False)}")
    print(f"  Latency: {translate2_latency_ms:.2f}ms")
    print(f"  ✓ Back-translation successful")
    print()

    # Calculate total metrics
    total_latency = (
        detect_latency_ms +
        translate1_latency_ms +
        detect_ja_latency_ms +
        translate2_latency_ms
    )

    # Compare original and back-translated text
    # Calculate simple word similarity
    original_words = set(test_text.lower().split())
    back_words = set(back_translated_text.lower().split())
    common_words = original_words.intersection(back_words)

    if len(original_words) > 0:
        word_similarity = len(common_words) / len(original_words)
    else:
        word_similarity = 0.0

    # Summary
    summary = {
        "original_text": test_text,
        "japanese_translation": japanese_text,
        "back_translation": back_translated_text,
        "total_latency_ms": round(total_latency, 2),
        "average_latency_per_step_ms": round(total_latency / 4, 2),
        "word_similarity": round(word_similarity, 2),
        "common_words": list(common_words),
        "all_detections_correct": (
            lang_code == source_lang and
            ja_lang_code == intermediate_lang
        ),
        "success": True
    }

    results["summary"] = summary
    results["success"] = True

    # Get cache stats
    cache_stats = get_cache_stats()
    results["cache_stats"] = cache_stats

    return results


def print_summary(results):
    """Print test summary."""
    print("=" * 70)
    print("TEST SUMMARY")
    print("=" * 70)
    print()

    if not results.get("success", False):
        print("❌ TEST FAILED")
        if "error" in results:
            print(f"Error: {results['error']}")
        return

    summary = results.get("summary", {})

    print(f"✓ Original Text:      {summary['original_text']}")
    print(f"✓ Japanese:           {summary['japanese_translation']}")
    print(f"✓ Back-translation:   {summary['back_translation']}")
    print()
    print(f"Total Latency:        {summary['total_latency_ms']:.2f}ms")
    print(f"Avg per Step:         {summary['average_latency_per_step_ms']:.2f}ms")
    print(f"Word Similarity:      {summary['word_similarity']:.0%}")
    print(f"Common Words:         {', '.join(summary['common_words'])}")
    print(f"All Detections OK:    {'✓ Yes' if summary['all_detections_correct'] else '✗ No'}")
    print()
    print(f"Cache Entries:        {results['cache_stats']['total_entries']}")
    print(f"Cache Hits:           {results['cache_stats']['total_hits']}")
    print()
    print("✅ TEST PASSED")
    print()


def main():
    """Main test execution."""
    try:
        # Run the test
        results = run_e2e_test()

        # Print human-readable summary
        print_summary(results)

        # Print JSON results
        print("=" * 70)
        print("JSON RESULTS")
        print("=" * 70)
        print()
        print(json.dumps(results, indent=2, ensure_ascii=False))
        print()

        # Return exit code
        return 0 if results.get("success", False) else 1

    except Exception as e:
        print(f"❌ Test failed with exception: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()

        error_result = {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__
        }
        print(json.dumps(error_result, indent=2))
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)
