# Python Lesson 04 — Integrating Google Gemini into PlayForge AI

Welcome to Module 04 of **PlayForge AI – Intelligent Game Content Engine**.
In this lesson, you integrate the official **Google Gen AI SDK (`google-genai`)** into the FastAPI backend so PlayForge AI can generate original, structured game concepts while staying safe, testable, and cost-aware.

- **Gemini service:** [gemini_service.py](../backend/gemini_service.py)
- **FastAPI integration:** [api.py](../backend/api.py)
- **Mocked tests:** [test_gemini_service.py](../tests/test_gemini_service.py)
- **Env template:** [.env.example](../.env.example)

---

## 1. What Is an LLM?

An **LLM** (Large Language Model) is an AI model trained on vast amounts of text to understand instructions and generate human-like text, code, or structured data. Instead of hard-coding every story combination (like Lesson 01), an LLM invents fresh concepts tailored to a user's genre, difficulty, player count, and theme.

---

## 2. How the Gemini API Works

We use the current official SDK: **`google-genai`** (never the deprecated `google-generativeai` package).

```python
from google import genai
from google.genai import types

client = genai.Client(api_key=api_key, http_options=types.HttpOptions(timeout=20000))
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=prompt,
    config=config,
)
```

Your Python backend sends an HTTPS request to Google's Gemini API, receives a generated response (plus optional token usage metadata), validates it, and returns clean JSON to your API caller.

---

## 3. API Authentication & Secret Management

- Store your real key **only** in a local `.env` file (`GEMINI_API_KEY=...`).
- `.gitignore` blocks `.env` and `.env.*`, while allowing `!.env.example` so safe placeholders stay tracked in Git.
- `backend/api.py` calls `load_dotenv()` on startup to read `.env`.
- Never print, log, commit, or return `GEMINI_API_KEY` in API responses. `/health` only reports `ai_provider_configured: true/false`.

---

## 4. System Instructions & Prompt Engineering

- **System instruction** (`SYSTEM_INSTRUCTION`): sets the AI's role, tone, and rules ("You are PlayForge AI, an expert game designer... Return only valid JSON...").
- **User prompt** (`build_game_prompt`): supplies the specific task inputs (`genre`, `difficulty`, `max_players`, and optional `theme`).

Separating system instructions from user input keeps outputs consistent and makes prompt tuning easier.

---

## 5. Temperature & Generation Settings

- **`temperature` (e.g., `0.7`):** Controls creativity vs. predictability.
  - Lower (`0.0–0.3`): focused, deterministic answers.
  - Higher (`0.7–1.0`): more creative variety (great for game brainstorming).
- **`max_output_tokens` (e.g., `1024`):** Caps response length to control latency and cost.

---

## 6. Structured JSON Output & Pydantic Validation

LLMs can occasionally return extra text or omit a field. We defend against this with two layers:
1. Pass `response_mime_type="application/json"` and `response_schema=AIGameIdea` in `GenerateContentConfig`.
2. Strictly validate `response.text` using Pydantic:
   ```python
   AIGameIdea.model_validate_json(raw_text)
   ```
   Required fields: `title`, `description`, `genre`, `difficulty`, `max_players`, `setting`, `core_mechanics`, and `target_audience`.

If Gemini returns empty, malformed, or incomplete JSON, `GeminiOutputValidationError` is raised and the API responds with `502 Bad Gateway`—never silently returning bad data or fake sample output.

---

## 7. API Errors, Timeouts & Retries

Real AI services can fail transiently. `GeminiGameService`:
- Sets an explicit HTTP timeout (`GEMINI_TIMEOUT_SECONDS`, default `20s`).
- Retries transient errors (`429`, timeouts, `5xx`) up to `max_retries` times with exponential backoff.
- Maps errors cleanly to FastAPI HTTP responses (never exposing stack traces or secrets):

| Failure | Exception | HTTP Status |
| --- | --- | --- |
| Missing `GEMINI_API_KEY` | `GeminiConfigurationError` | `503 Service Unavailable` |
| Rate limit / quota hit | `GeminiRateLimitError` | `429 Too Many Requests` |
| Request timeout | `GeminiTimeoutError` | `504 Gateway Timeout` |
| Malformed/incomplete JSON | `GeminiOutputValidationError` | `502 Bad Gateway` |
| Other Gemini API error | `GeminiServiceError` | `502 Bad Gateway` |

---

## 8. Token Usage & Cost Awareness

AI APIs are priced by **tokens** (roughly ~4 characters per token in English).
- `prompt_tokens`: input tokens you send (system instruction + prompt).
- `output_tokens`: tokens the model generates.
- `total_tokens`: sum of both.

`GeminiGameService` extracts these safely from `response.usage_metadata` and returns them inside `token_usage` on `source="gemini"` responses so you can monitor costs as you build.

---

## 9. Sample vs. Gemini Provider (No Silent Fallback)

`POST /games/generate` accepts `"provider": "sample"` (default) or `"provider": "gemini"`:
- Responses clearly include `"source": "sample"` or `"source": "gemini"`.
- If you request `"provider": "gemini"` and it fails, the API returns an explicit HTTP error—it **never** silently substitutes a sample idea.

---

## 10. Configuring Your API Key Locally

1. Copy the template:
   ```bash
   cp .env.example .env
   ```
2. Open `.env` locally and replace `your_gemini_api_key_here` with your key from Google AI Studio.
3. Start the server:
   ```bash
   .venv/bin/uvicorn backend.api:app --reload
   ```
4. Check `GET http://127.0.0.1:8000/health` — confirm `"ai_provider_configured": true`.
5. Run all automated (mocked, quota-free) tests:
   ```bash
   .venv/bin/pytest -v
   ```

---

## 11. Practice Exercises

1. **Tune creativity:** Try calling `GeminiGameService` (or changing `GEMINI_TEMPERATURE` in `.env`) with `0.2` vs `0.9` and compare how varied the game titles become.
2. **Add a `tone` field to `AIGameIdea`:** Update the Pydantic model, prompt, and mocked test payload to include a required `tone` string.
3. **Add retry logging:** Inside `generate_game_idea()`, print which attempt number is running when a retry happens (without printing `api_key`).
4. **Test a `500` API error:** Write a pytest test in `tests/test_gemini_service.py` mocking `errors.APIError(500, ...)` and verifying the service retries before raising `GeminiServiceError`.
5. **Measure prompt length:** Write a quick check using `build_game_prompt()` to see how adding a long `theme` increases prompt size (and therefore token usage).
