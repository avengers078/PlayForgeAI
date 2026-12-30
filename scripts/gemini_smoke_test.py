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
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.gemini_service import GeminiGameService, GeminiServiceError  # noqa: E402


def main() -> int:
    load_dotenv(PROJECT_ROOT / ".env")

    if not os.getenv("GEMINI_API_KEY", "").strip():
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
        print(f"[Failed] Live Gemini request failed: {error}")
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
