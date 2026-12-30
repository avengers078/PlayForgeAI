"""
Mocked automated tests for PlayForge AI Lesson 04 Gemini integration.
Never makes real network requests or consumes Gemini API quota.
"""

import json
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.genai import errors

from backend.api import app, get_gemini_service
from backend.gemini_service import (
    GeminiConfigurationError,
    GeminiGameService,
    GeminiOutputValidationError,
    GeminiRateLimitError,
    GeminiServiceError,
    GeminiTimeoutError,
)


def _valid_ai_payload() -> dict:
    return {
        "title": "Orbit Drift",
        "description": "Navigate a failing solar relay and rescue stranded crew members across shifting gravity zones.",
        "genre": "Sci-Fi",
        "difficulty": "Hard",
        "max_players": 4,
        "setting": "A fractured orbital ring orbiting a dying red dwarf star",
        "core_mechanics": ["Zero-G grappling", "Co-op power routing", "Dynamic hazard puzzles"],
        "target_audience": "Strategy and co-op action players aged 13+",
    }


def _make_mock_client(generate_fn):
    return SimpleNamespace(models=SimpleNamespace(generate_content=generate_fn))


def _make_mock_response(text: str, prompt_tokens: int = 85, output_tokens: int = 140):
    usage = SimpleNamespace(
        prompt_token_count=prompt_tokens,
        candidates_token_count=output_tokens,
        total_token_count=prompt_tokens + output_tokens,
    )
    return SimpleNamespace(text=text, usage_metadata=usage)


# ------------------------------------------------------------------------------
# Unit tests for GeminiGameService
# ------------------------------------------------------------------------------

def test_gemini_service_success_with_mock() -> None:
    payload = _valid_ai_payload()
    mock_client = _make_mock_client(
        lambda **kwargs: _make_mock_response(json.dumps(payload))
    )
    service = GeminiGameService(api_key="fake-test-key", client=mock_client, max_retries=0)

    result = service.generate_game_idea(
        genre="Sci-Fi",
        difficulty="Hard",
        max_players=4,
        theme="Broken orbital ring rescue mission",
    )

    assert result.idea.title == "Orbit Drift"
    assert result.idea.genre == "Sci-Fi"
    assert result.idea.difficulty == "Hard"
    assert result.idea.max_players == 4
    assert len(result.idea.core_mechanics) == 3
    assert result.idea.target_audience.startswith("Strategy")
    assert result.usage is not None
    assert result.usage.total_tokens == 225


def test_gemini_service_rejects_invalid_json() -> None:
    mock_client = _make_mock_client(lambda **kwargs: _make_mock_response("{not valid json"))
    service = GeminiGameService(api_key="fake-test-key", client=mock_client, max_retries=0)

    with pytest.raises(GeminiOutputValidationError):
        service.generate_game_idea(genre="Sci-Fi", difficulty="Normal", max_players=1)


def test_gemini_service_rejects_incomplete_schema() -> None:
    incomplete = {"title": "Missing Fields", "genre": "Fantasy"}
    mock_client = _make_mock_client(
        lambda **kwargs: _make_mock_response(json.dumps(incomplete))
    )
    service = GeminiGameService(api_key="fake-test-key", client=mock_client, max_retries=0)

    with pytest.raises(GeminiOutputValidationError):
        service.generate_game_idea(genre="Fantasy", difficulty="Easy", max_players=2)


def test_gemini_service_missing_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    service = GeminiGameService(api_key="")

    with pytest.raises(GeminiConfigurationError):
        service.generate_game_idea(genre="Sci-Fi", difficulty="Normal", max_players=1)


def test_gemini_service_timeout_error() -> None:
    def raise_timeout(**kwargs):
        raise TimeoutError("request timed out")

    service = GeminiGameService(
        api_key="fake-test-key",
        client=_make_mock_client(raise_timeout),
        max_retries=1,
        retry_backoff_seconds=0.0,
    )

    with pytest.raises(GeminiTimeoutError):
        service.generate_game_idea(genre="Mystery", difficulty="Normal", max_players=1)


def test_gemini_service_rate_limit_error() -> None:
    def raise_rate_limit(**kwargs):
        raise errors.APIError(429, {"error": {"message": "Quota exceeded"}})

    service = GeminiGameService(
        api_key="fake-test-key",
        client=_make_mock_client(raise_rate_limit),
        max_retries=1,
        retry_backoff_seconds=0.0,
    )

    with pytest.raises(GeminiRateLimitError):
        service.generate_game_idea(genre="Cyberpunk", difficulty="Hard", max_players=2)


def test_gemini_service_generic_api_error() -> None:
    def raise_api_error(**kwargs):
        raise errors.APIError(404, {"error": {"message": "Model not found"}})

    service = GeminiGameService(
        api_key="fake-test-key",
        client=_make_mock_client(raise_api_error),
        max_retries=0,
    )

    with pytest.raises(GeminiServiceError, match=r"HTTP 404") as exc_info:
        service.generate_game_idea(genre="Fantasy", difficulty="Normal", max_players=1)
    assert "fake-test-key" not in str(exc_info.value)


def test_gemini_service_reads_model_from_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    default_service = GeminiGameService(api_key="fake-test-key")
    assert default_service.model == "gemini-3.5-flash-lite"

    monkeypatch.setenv("GEMINI_MODEL", "custom-test-model")
    env_service = GeminiGameService(api_key="fake-test-key")
    assert env_service.model == "custom-test-model"


@pytest.mark.parametrize("code", [500, 502, 503])
def test_gemini_service_preserves_5xx_status_and_hides_secrets(code: int) -> None:
    secret_key = "fake-secret-key-xyz"
    attempts = 0

    def raise_5xx(**kwargs):
        nonlocal attempts
        attempts += 1
        raise errors.APIError(
            code,
            {"error": {"status": "UNAVAILABLE", "message": f"Server error with key {secret_key}"}},
        )

    service = GeminiGameService(
        api_key=secret_key,
        client=_make_mock_client(raise_5xx),
        max_retries=1,
        retry_backoff_seconds=0.0,
    )

    with pytest.raises(GeminiServiceError) as exc_info:
        service.generate_game_idea(genre="Sci-Fi", difficulty="Normal", max_players=1)

    assert f"HTTP {code}" in str(exc_info.value)
    assert secret_key not in str(exc_info.value)
    assert isinstance(exc_info.value.__cause__, errors.APIError)
    assert attempts == 2  # verifies retry behavior preserved


def test_smoke_test_diagnostic_sanitizes_secrets() -> None:
    from scripts.gemini_smoke_test import format_failure_diagnostics

    secret_key = "my-local-secret-123"
    api_err = errors.APIError(
        503,
        {
            "error": {
                "status": "UNAVAILABLE",
                "message": f"Backend overloaded; key={secret_key} token=AIzaSyFakeToken1234567890 Bearer abc.def.ghi",
            }
        },
    )
    wrapped = GeminiServiceError("Gemini API is temporarily unavailable (HTTP 503).")
    wrapped.__cause__ = api_err

    lines = format_failure_diagnostics(wrapped, api_key=secret_key)
    joined = "\n".join(lines)
    assert "HTTP Code: 503" in joined
    assert "UNAVAILABLE" in joined
    assert secret_key not in joined
    assert "AIzaSyFakeToken" not in joined
    assert "abc.def.ghi" not in joined
    assert "[REDACTED]" in joined


# ------------------------------------------------------------------------------
# FastAPI integration tests (with dependency override — zero real API calls)
# ------------------------------------------------------------------------------

@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_api_sample_provider_marked_clearly(client: TestClient) -> None:
    response = client.post(
        "/games/generate",
        json={"genre": "Fantasy", "difficulty": "Easy", "max_players": 2, "provider": "sample"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["source"] == "sample"
    assert body["ai_model"] is None


def test_api_gemini_provider_success(client: TestClient) -> None:
    payload = _valid_ai_payload()
    mock_service = GeminiGameService(
        api_key="fake-test-key",
        client=_make_mock_client(lambda **kwargs: _make_mock_response(json.dumps(payload))),
        max_retries=0,
    )
    app.dependency_overrides[get_gemini_service] = lambda: mock_service

    response = client.post(
        "/games/generate",
        json={
            "genre": "Sci-Fi",
            "difficulty": "Hard",
            "max_players": 4,
            "theme": "Orbital ring rescue",
            "provider": "gemini",
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert body["source"] == "gemini"
    assert body["title"] == "Orbit Drift"
    assert body["target_audience"] == payload["target_audience"]
    assert body["core_mechanics"] == payload["core_mechanics"]
    assert body["ai_model"] == mock_service.model
    assert body["token_usage"]["total_tokens"] == 225


@pytest.mark.parametrize(
    ("service_factory", "expected_status"),
    [
        (lambda: GeminiGameService(api_key=""), 503),
        (
            lambda: GeminiGameService(
                api_key="fake-key",
                client=_make_mock_client(
                    lambda **kw: (_ for _ in ()).throw(
                        errors.APIError(429, {"error": {"message": "Rate limit"}})
                    )
                ),
                max_retries=0,
            ),
            429,
        ),
        (
            lambda: GeminiGameService(
                api_key="fake-key",
                client=_make_mock_client(
                    lambda **kw: (_ for _ in ()).throw(TimeoutError("timed out"))
                ),
                max_retries=0,
            ),
            504,
        ),
        (
            lambda: GeminiGameService(
                api_key="fake-key",
                client=_make_mock_client(lambda **kw: _make_mock_response("{broken json")),
                max_retries=0,
            ),
            502,
        ),
    ],
)
def test_api_gemini_errors_do_not_silently_fallback(
    client: TestClient,
    service_factory,
    expected_status: int,
) -> None:
    app.dependency_overrides[get_gemini_service] = service_factory

    response = client.post(
        "/games/generate",
        json={"genre": "Sci-Fi", "difficulty": "Normal", "max_players": 2, "provider": "gemini"},
    )
    assert response.status_code == expected_status
    body = response.json()
    assert "detail" in body
    assert "fake-key" not in str(body)
    assert "Traceback" not in str(body)
