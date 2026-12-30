# Python Lesson 03 — Building a REST API with FastAPI

Welcome to Module 03 of **PlayForge AI – Intelligent Game Content Engine**.
In this lesson, you turn the Python logic from Lessons 01 and 02 into a working, tested **REST API** using **FastAPI**, **Uvicorn**, **Pydantic**, and **Pytest**.

- **API code:** [api.py](../backend/api.py)
- **Automated tests:** [test_api.py](../tests/test_api.py)
- **Dependencies:** [requirements.txt](../requirements.txt)
- **Safe env template:** [.env.example](../.env.example)

---

## 1. What Is an API?

An **API** (Application Programming Interface) is a contract that lets two programs talk to each other over a network.
For PlayForge AI, your future web frontend (or mobile app) will send requests to your Python **backend API**, which will validate the input, generate game content, and return structured **JSON**.

---

## 2. HTTP Fundamentals & REST Architecture

Every time a client calls a REST API, it sends an **HTTP request** and receives an **HTTP response**.

### Common HTTP Methods
- **`GET`** — Retrieve data (read-only). Example: `GET /games`, `GET /games/1`, `GET /health`.
- **`POST`** — Submit data to create or trigger something. Example: `POST /games/generate`.

### Common HTTP Status Codes
| Code | Meaning | When PlayForge AI Uses It |
| --- | --- | --- |
| `200 OK` | Request succeeded | `GET /health`, `GET /games`, `GET /games/{id}` |
| `201 Created` | New resource generated | `POST /games/generate` |
| `400 Bad Request` | Client sent invalid business data | Unsupported genre (e.g., `"Horror"`) |
| `404 Not Found` | Requested item does not exist | `GET /games/999` |
| `422 Unprocessable Entity` | Request failed schema validation | Invalid difficulty or `max_players: 99` |
| `500 Internal Server Error` | Unexpected server-side problem | Missing/corrupt `data/game_ideas.json` |

### Request and Response Bodies
- A **`POST` request body** carries JSON data from the client:
  ```json
  {
    "genre": "Sci-Fi",
    "difficulty": "Hard",
    "max_players": 4
  }
  ```
- The **response body** returns JSON back to the client with the generated game idea.

---

## 3. How FastAPI Works

FastAPI maps URL paths and HTTP methods to regular Python functions using decorators:

```python
@app.get("/health", response_model=HealthResponse)
def get_health() -> HealthResponse:
    return HealthResponse(...)
```

It also gives you **automatic interactive API documentation** powered by OpenAPI:
- Swagger UI: `/docs`
- Raw OpenAPI schema: `/openapi.json`

**Uvicorn** is the lightweight ASGI web server that runs your FastAPI app and listens for incoming HTTP requests.

---

## 4. What Pydantic Does

**Pydantic** validates data using Python type hints. In `backend/api.py`:

```python
class GenerateGameRequest(BaseModel):
    genre: str = Field(..., min_length=1)
    difficulty: Literal["Easy", "Normal", "Hard"] = "Normal"
    max_players: int = Field(default=1, ge=1, le=16)
```

- If a client sends `"max_players": 99` or `"difficulty": "Impossible"`, Pydantic **automatically rejects** the request with `422 Unprocessable Entity` and explains exactly which field failed.
- Response models (`HealthResponse`, `GameIdeaResponse`) guarantee that every response follows a consistent JSON structure.

---

## 5. Reusing Lessons 01 & 02 (No Duplication)

Instead of rewriting game generation logic:
- `backend/api.py` imports `generate_game_idea` and `available_genres` from [main.py](../backend/main.py).
- It imports `GameIdea`, `DEFAULT_DATA_FILE`, and `load_game_ideas` from [lesson_02.py](../backend/lesson_02.py).

Both Lesson 01 and Lesson 02 remain completely untouched.

---

## 6. Environment Variables & Secret Management

Never hard-code API keys in Python files or commit `.env` files to Git.
In `backend/api.py`:
- We read configuration with `os.getenv(...)` (`PLAYFORGE_ENV`, `PLAYFORGE_VERSION`, `GEMINI_API_KEY`).
- `/health` only reports a boolean (`ai_provider_configured: true/false`) — **never** the actual key value.
- [.env.example](../.env.example) documents expected variable names using safe placeholders.

---

## 7. How to Run & Test Endpoints

### Start the Backend Server
From the `PlayForgeAI` project root:
```bash
.venv/bin/uvicorn backend.api:app --reload
```
Then open in your browser:
- Interactive Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON schema: `http://127.0.0.1:8000/openapi.json`

### Try Endpoints with `curl`
```bash
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/games
curl http://127.0.0.1:8000/games/1
curl -X POST http://127.0.0.1:8000/games/generate \
  -H "Content-Type: application/json" \
  -d '{"genre": "Sci-Fi", "difficulty": "Hard", "max_players": 4}'
```

### Run Automated Tests with Pytest
```bash
.venv/bin/pytest -v
```

---

## 8. How This Connects to Gemini in a Future Module

Right now, `POST /games/generate` calls our local rule-based function `generate_game_idea()`.
Later, you will:
1. Store your real `GEMINI_API_KEY` inside a local `.env` file (ignored by `.gitignore`).
2. Create a service function (e.g., `generate_with_gemini(genre, difficulty, max_players)`) that asks Gemini to return JSON matching `GameIdeaResponse`.
3. Validate Gemini's JSON output with **Pydantic / `GameIdea`** (catching invalid JSON safely just like Lesson 02!).
4. Plug that service into `POST /games/generate` **without changing the API contract**.

---

## 9. Practice Exercises

1. **Add a query filter to `GET /games`:** Accept an optional `genre: str | None = None` query parameter so `GET /games?genre=Sci-Fi` returns only matching games.
2. **Add a `GET /genres` endpoint:** Return `available_genres` as JSON so a frontend can populate a dropdown menu.
3. **Add a `seed` field to `GenerateGameRequest`:** Pass an optional `seed: int | None = None` through to `generate_game_idea()` for reproducible results.
4. **Add a test for `difficulty` default:** Write a pytest test that sends only `{"genre": "Fantasy"}` to `POST /games/generate` and asserts `difficulty == "Normal"` and `max_players == 1`.
5. **Inspect Swagger UI:** Start the server, open `/docs`, and test every endpoint directly using the **Try it out** button.
