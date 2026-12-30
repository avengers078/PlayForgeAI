"""
Optional manual live Gemini smoke test for PlayForge AI.

IMPORTANT:
- This script is NEVER executed automatically by pytest or GitHub Actions CI.
- It makes a single live Gemini API request ONLY when GEMINI_API_KEY is explicitly
  configured in your local environment or `.env` file.
- It NEVER prints, logs, or returns the API key value.

Usage:
    .venv/bin/python scripts/gemini_smoke_test.py
"""

import os
import re
import sys
from pathlib import Path

from dotenv import load_dotenv
from google.genai import errors

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.gemini_service import GeminiGameService, GeminiServiceError  # noqa: E402

MAX_DIAGNOSTIC_LENGTH = 240


def sanitize_diagnostic(text: str | None, api_key: str = "") -> str:
    """Scrub potential secrets/tokens and truncate diagnostic messages safely."""
    if not text:
        return ""
    cleaned = str(text)
    if api_key and api_key in cleaned:
        cleaned = cleaned.replace(api_key, "[REDACTED]")
    cleaned = re.sub(r"AIza[0-9A-Za-z_-]{10,}", "[REDACTED]", cleaned)
    cleaned = re.sub(r"(?i)bearer\s+[0-9A-Za-z._-]+", "Bearer [REDACTED]", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > MAX_DIAGNOSTIC_LENGTH:
        return cleaned[: MAX_DIAGNOSTIC_LENGTH - 3] + "..."
    return cleaned


def format_failure_diagnostics(error: GeminiServiceError, api_key: str = "") -> list[str]:
    """Build safe diagnostic lines from a chained google-genai APIError if present."""
    lines = [f"[Failed] Live Gemini request failed: {error}"]
    cause = error.__cause__
    if isinstance(cause, errors.APIError):
        code = getattr(cause, "code", None)
        if isinstance(code, int):
            lines.append(f"  HTTP Code: {code}")
        status = sanitize_diagnostic(getattr(cause, "status", None), api_key)
        if status:
            lines.append(f"  Status   : {status}")
        try:
            message = sanitize_diagnostic(getattr(cause, "message", None), api_key)
        except Exception:
            message = ""
        if message:
            lines.append(f"  Message  : {message}")
    return lines


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")
    api_key = os.getenv("GEMINI_API_KEY", "").strip()

    if not api_key:
        print("[Skipped] GEMINI_API_KEY is not configured. No live API call was made.")
        print("Add GEMINI_API_KEY to your local .env file and re-run this script to verify live generation.")
        return 0

    print("[Live Check] GEMINI_API_KEY detected (value hidden). Sending one test request...")
    service = GeminiGameService(max_retries=0)
    try:
        result = service.generate_game_idea(
            genre="Sci-Fi",
            difficulty="Normal",
            max_players=2,
            theme="A compact orbital salvage mission with cooperative puzzle mechanics.",
        )
    except GeminiServiceError as error:
        for line in format_failure_diagnostics(error, api_key=api_key):
            print(line)
        return 1

    print("[Success] Live Gemini response validated against AIGameIdea schema.")
    print(f"  Model : {result.model}")
    print(f"  Title : {result.idea.title}")
    print(f"  Genre : {result.idea.genre}")
    if result.usage is not None:
        print(
            "  Tokens: "
            f"prompt={result.usage.prompt_tokens}, "
            f"output={result.usage.output_tokens}, "
            f"total={result.usage.total_tokens}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
