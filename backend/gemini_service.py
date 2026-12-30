"""
PlayForge AI - Lesson 04: Google Gemini LLM Service
===================================================
Provides structured game idea generation using the official `google-genai` SDK.

Key engineering practices demonstrated:
- Environment-based API authentication (no hard-coded secrets)
- System instructions and clear prompt engineering
- Temperature & output token configuration
- Structured JSON output validated strictly with Pydantic
- Timeout handling, limited retries for transient errors, and clean exceptions
- Token usage tracking without leaking API keys or stack traces
"""

import json
import os
import time
from typing import Any, Literal

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field, ValidationError

DifficultyLevel = Literal["Easy", "Normal", "Hard"]

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_TIMEOUT_SECONDS = 20.0
DEFAULT_TEMPERATURE = 0.7
DEFAULT_MAX_OUTPUT_TOKENS = 1024

SYSTEM_INSTRUCTION = (
    "You are PlayForge AI, an expert game designer. "
    "Generate creative, original, feasible game concepts that strictly follow the "
    "requested genre, difficulty, maximum player count, and optional theme. "
    "Return only valid JSON matching the requested schema. "
    "Keep content concise, coherent, and suitable for a general gaming audience."
)


# ==============================================================================
# 1. CUSTOM EXCEPTIONS (SAFE ERROR BOUNDARIES)
# ==============================================================================

class GeminiServiceError(Exception):
    """Base error raised when Gemini game generation fails."""


class GeminiConfigurationError(GeminiServiceError):
    """Raised when required Gemini configuration (like GEMINI_API_KEY) is missing."""


class GeminiRateLimitError(GeminiServiceError):
    """Raised when the Gemini API rejects a request due to rate limits (HTTP 429)."""


class GeminiTimeoutError(GeminiServiceError):
    """Raised when a Gemini API request times out."""


class GeminiOutputValidationError(GeminiServiceError):
    """Raised when Gemini returns malformed or incomplete structured output."""


# ==============================================================================
# 2. PYDANTIC STRUCTURED OUTPUT SCHEMAS
# ==============================================================================

class AIGameIdea(BaseModel):
    """Strict schema that every Gemini-generated game idea must satisfy."""

    title: str = Field(..., min_length=1, max_length=120)
    description: str = Field(..., min_length=10, max_length=1000)
    genre: str = Field(..., min_length=1, max_length=50)
    difficulty: DifficultyLevel
    max_players: int = Field(..., ge=1, le=16)
    setting: str = Field(..., min_length=3, max_length=300)
    core_mechanics: list[str] = Field(..., min_length=1, max_length=8)
    target_audience: str = Field(..., min_length=3, max_length=150)


class TokenUsage(BaseModel):
    """Tracks token consumption returned by Gemini for cost awareness."""

    prompt_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


class GeminiGenerationResult(BaseModel):
    """Container pairing a validated game idea with generation metadata."""

    idea: AIGameIdea
    model: str
    usage: TokenUsage | None = None


# ==============================================================================
# 3. PROMPT BUILDER
# ==============================================================================

def build_game_prompt(
    genre: str,
    difficulty: DifficultyLevel,
    max_players: int,
    theme: str | None = None,
) -> str:
    """Build a clear, structured user prompt for Gemini."""
    lines = [
        "Generate one original game concept with these requirements:",
        f"- Genre: {genre}",
        f"- Difficulty: {difficulty}",
        f"- Max players: {max_players}",
    ]
    if theme and theme.strip():
        lines.append(f"- Theme or description: {theme.strip()}")
    else:
        lines.append("- Theme or description: Open-ended; surprise me with a strong hook.")

    lines.append(
        "Return JSON containing: title, description, genre, difficulty, "
        "max_players, setting, core_mechanics (list of strings), and target_audience."
    )
    return "\n".join(lines)


def _extract_usage(response: Any) -> TokenUsage | None:
    """Safely extract token usage counts if the SDK response provides them."""
    meta = getattr(response, "usage_metadata", None)
    if meta is None:
        return None
    return TokenUsage(
        prompt_tokens=getattr(meta, "prompt_token_count", None),
        output_tokens=getattr(meta, "candidates_token_count", None),
        total_tokens=getattr(meta, "total_token_count", None),
    )


def _is_timeout_error(error: Exception) -> bool:
    """Detect timeout exceptions across SDK/HTTP layers without fragile string checks."""
    if isinstance(error, TimeoutError):
        return True
    name = error.__class__.__name__.lower()
    return "timeout" in name


# ==============================================================================
# 4. GEMINI SERVICE
# ==============================================================================

class GeminiGameService:
    """Wraps the official `google-genai` SDK with validation and error handling."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        timeout_seconds: float | None = None,
        temperature: float | None = None,
        max_retries: int = 1,
        retry_backoff_seconds: float = 0.5,
        client: Any | None = None,
    ) -> None:
        self.api_key = (
            api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")
        ).strip()
        self.model = (
            model or os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL)
        ).strip()
        self.timeout_seconds = (
            timeout_seconds
            if timeout_seconds is not None
            else float(os.getenv("GEMINI_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS))
        )
        self.temperature = (
            temperature
            if temperature is not None
            else float(os.getenv("GEMINI_TEMPERATURE", DEFAULT_TEMPERATURE))
        )
        self.max_retries = max(0, max_retries)
        self.retry_backoff_seconds = max(0.0, retry_backoff_seconds)
        self._client = client

    def _get_client(self) -> Any:
        """Return an injected client (for tests) or initialize a real genai.Client."""
        if self._client is not None:
            return self._client

        if not self.api_key:
            raise GeminiConfigurationError(
                "GEMINI_API_KEY is not configured. Add it to your local .env file to use the Gemini provider."
            )

        timeout_ms = int(self.timeout_seconds * 1000)
        self._client = genai.Client(
            api_key=self.api_key,
            http_options=types.HttpOptions(timeout=timeout_ms),
        )
        return self._client

    def _validate_response_text(self, raw_text: str | None) -> AIGameIdea:
        """Parse and validate Gemini's JSON response against AIGameIdea."""
        if not raw_text or not raw_text.strip():
            raise GeminiOutputValidationError("Gemini returned an empty response.")

        try:
            # Verify raw text is valid JSON and strictly matches AIGameIdea
            return AIGameIdea.model_validate_json(raw_text)
        except (ValidationError, json.JSONDecodeError, ValueError) as error:
            raise GeminiOutputValidationError(
                "Gemini returned malformed or incomplete structured output."
            ) from error

    def generate_game_idea(
        self,
        genre: str,
        difficulty: DifficultyLevel,
        max_players: int,
        theme: str | None = None,
        system_instruction: str | None = None,
    ) -> GeminiGenerationResult:
        """
        Call Gemini to generate a structured game concept.

        Retries transient rate-limit (429), timeout, and 5xx errors up to
        `self.max_retries` times with simple exponential backoff.
        """
        client = self._get_client()
        prompt = build_game_prompt(
            genre=genre,
            difficulty=difficulty,
            max_players=max_players,
            theme=theme,
        )
        effective_instruction = (
            system_instruction.strip()
            if system_instruction and system_instruction.strip()
            else SYSTEM_INSTRUCTION
        )
        config = types.GenerateContentConfig(
            system_instruction=effective_instruction,
            temperature=self.temperature,
            response_mime_type="application/json",
            response_schema=AIGameIdea,
            max_output_tokens=DEFAULT_MAX_OUTPUT_TOKENS,
        )

        last_error: GeminiServiceError | None = None
        last_cause: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                response = client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config,
                )
            except errors.APIError as error:
                status_code = getattr(error, "code", None)
                last_cause = error
                if status_code == 429:
                    last_error = GeminiRateLimitError(
                        "Gemini API rate limit reached. Please try again shortly."
                    )
                elif status_code in (408, 504):
                    last_error = GeminiTimeoutError(
                        "Gemini API request timed out. Please try again."
                    )
                elif status_code is not None and status_code >= 500:
                    last_error = GeminiServiceError(
                        f"Gemini API is temporarily unavailable (HTTP {status_code})."
                    )
                else:
                    detail = (
                        f"Gemini API request failed (HTTP {status_code})."
                        if status_code is not None
                        else "Gemini API request failed."
                    )
                    raise GeminiServiceError(detail) from error
            except Exception as error:
                if _is_timeout_error(error):
                    last_cause = error
                    last_error = GeminiTimeoutError(
                        "Gemini API request timed out. Please try again."
                    )
                else:
                    raise GeminiServiceError(
                        "Unexpected error while communicating with Gemini."
                    ) from error
            else:
                idea = self._validate_response_text(getattr(response, "text", None))
                return GeminiGenerationResult(
                    idea=idea,
                    model=self.model,
                    usage=_extract_usage(response),
                )

            if attempt < self.max_retries and self.retry_backoff_seconds > 0:
                time.sleep(self.retry_backoff_seconds * (2 ** attempt))

        assert last_error is not None
        if last_cause is not None:
            raise last_error from last_cause
        raise last_error
