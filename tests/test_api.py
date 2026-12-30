"""
Automated tests for PlayForge AI Lesson 03 FastAPI backend (`backend/api.py`).
"""

from fastapi.testclient import TestClient

from backend.api import app

client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200

    body = response.json()
    assert body["status"] == "ok"
    assert body["app_name"] == "PlayForge AI"
    assert "supported_genres" in body
    assert "Sci-Fi" in body["supported_genres"]
    # Ensure secrets are never leaked in health response
    assert "GEMINI_API_KEY" not in str(body)


def test_list_games() -> None:
    response = client.get("/games")
    assert response.status_code == 200

    games = response.json()
    assert isinstance(games, list)
    assert len(games) >= 1
    first = games[0]
    assert first["id"] == 1
    assert "title" in first
    assert "genre" in first
    assert "mode" in first


def test_get_game_by_id_success() -> None:
    response = client.get("/games/1")
    assert response.status_code == 200

    game = response.json()
    assert game["id"] == 1
    assert game["title"] == "Starbound Chronicles"


def test_get_game_by_id_not_found() -> None:
    response = client.get("/games/999")
    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()


def test_get_game_by_id_invalid_type() -> None:
    response = client.get("/games/abc")
    assert response.status_code == 422


def test_generate_game_success() -> None:
    payload = {
        "genre": "sci-fi",
        "difficulty": "Hard",
        "max_players": 4,
    }
    response = client.post("/games/generate", json=payload)
    assert response.status_code == 201

    body = response.json()
    assert body["genre"] == "Sci-Fi"
    assert body["difficulty"] == "Hard"
    assert body["max_players"] == 4
    assert body["mode"] == "Multiplayer (Up to 4 players)"
    assert body["title"]
    assert body["setting"]
    assert body["core_mechanic"]
    assert body["goal"]


def test_generate_game_unsupported_genre() -> None:
    payload = {
        "genre": "Horror",
        "difficulty": "Normal",
        "max_players": 2,
    }
    response = client.post("/games/generate", json=payload)
    assert response.status_code == 400
    assert "unsupported genre" in response.json()["detail"].lower()


def test_generate_game_invalid_difficulty() -> None:
    payload = {
        "genre": "Fantasy",
        "difficulty": "Impossible",
        "max_players": 2,
    }
    response = client.post("/games/generate", json=payload)
    assert response.status_code == 422


def test_generate_game_invalid_max_players() -> None:
    payload = {
        "genre": "Mystery",
        "difficulty": "Easy",
        "max_players": 99,
    }
    response = client.post("/games/generate", json=payload)
    assert response.status_code == 422


def test_swagger_docs_and_openapi_schema() -> None:
    docs_response = client.get("/docs")
    assert docs_response.status_code == 200
    assert "swagger" in docs_response.text.lower()

    openapi_response = client.get("/openapi.json")
    assert openapi_response.status_code == 200
    schema = openapi_response.json()
    assert "/health" in schema["paths"]
    assert "/games" in schema["paths"]
    assert "/games/{game_id}" in schema["paths"]
    assert "/games/generate" in schema["paths"]
