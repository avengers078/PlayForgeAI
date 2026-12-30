"""
Automated tests for Module 06: Persistent Storage, History APIs & DB Duplicate Detection.
Uses isolated temporary SQLite databases (provided by `tests/conftest.py`).
Never touches `data/playforge.db` or `data/game_ideas.json`.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.genai import errors
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.api import app, get_gemini_service
from backend.db.database import create_db_engine, init_db
from backend.db.models import EvaluationReportRecord, GameIdeaRecord
from backend.db.repository import GameRepository
from backend.evaluation_service import evaluate_game_idea
from backend.gemini_service import GeminiGameService


def _valid_idea(title: str = "Echoes of Kepler", genre: str = "Sci-Fi") -> dict:
    return {
        "title": title,
        "description": "Pilot a deep-sea probe beneath an alien ocean moon to map ruins and decode lost beacon signals.",
        "genre": genre,
        "difficulty": "Normal",
        "max_players": 1,
        "setting": "A frozen subsurface ocean on Kepler-442b filled with ancient trenches",
        "core_mechanics": ["Sonar exploration", "Acoustic puzzle decoding", "Submersible upgrades"],
        "target_audience": "Exploration and mystery fans aged 12+",
    }


def _make_mock_gemini_service(payload: dict) -> GeminiGameService:
    usage = SimpleNamespace(
        prompt_token_count=90,
        candidates_token_count=150,
        total_token_count=240,
    )
    response = SimpleNamespace(text=json.dumps(payload), usage_metadata=usage)
    client = SimpleNamespace(models=SimpleNamespace(generate_content=lambda **kw: response))
    return GeminiGameService(api_key="fake-key", client=client, max_retries=0)


# ------------------------------------------------------------------------------
# Database Initialization, Models & Repository Tests
# ------------------------------------------------------------------------------

def test_database_initialization_creates_tables(tmp_path: Path) -> None:
    db_file = tmp_path / "init_check.db"
    eng = create_db_engine(f"sqlite:///{db_file}")
    init_db(eng)
    tables = set(inspect(eng).get_table_names())
    eng.dispose()
    assert "game_ideas" in tables
    assert "evaluation_reports" in tables


def test_repository_save_retrieve_and_multiple_evaluations(
    isolated_test_db: sessionmaker,
) -> None:
    db: Session = isolated_test_db()
    try:
        repo = GameRepository(db)
        idea = repo.create_game_idea(
            title="Orbit Drift",
            description="Rescue stranded engineers across a crumbling solar relay ring.",
            genre="Sci-Fi",
            difficulty="Hard",
            max_players=4,
            setting="A fractured orbital ring near a red dwarf star",
            core_mechanics=["Zero-G grappling", "Power routing"],
            target_audience="Co-op strategy players aged 13+",
            provider="gemini",
            ai_model="gemini-2.5-flash",
            token_usage={"prompt_tokens": 90, "output_tokens": 150, "total_tokens": 240},
        )
        assert idea.id is not None

        # Save two evaluation reports for the same idea — neither should overwrite the other
        report_1 = evaluate_game_idea(_valid_idea(title="Orbit Drift"), reference_ideas=[])
        report_2 = evaluate_game_idea({"title": "Orbit Drift"}, reference_ideas=[])

        saved_1 = repo.create_evaluation_report(report_1, game_idea_id=idea.id)
        saved_2 = repo.create_evaluation_report(report_2, game_idea_id=idea.id)

        assert saved_1.id != saved_2.id
        history = repo.get_evaluations_for_game(idea.id)
        assert len(history) == 2
        assert history[0].id == saved_2.id  # newest-first
        assert history[1].id == saved_1.id

        # Verify ORM relationship loads properly
        fetched_idea = repo.get_game_idea(idea.id)
        assert fetched_idea is not None
        assert len(fetched_idea.evaluations) == 2
    finally:
        db.close()


def test_database_transaction_rollback_on_foreign_key_error(
    isolated_test_db: sessionmaker,
) -> None:
    db: Session = isolated_test_db()
    try:
        bad_report = EvaluationReportRecord(
            game_idea_id=99999,  # non-existent FK enforced by PRAGMA foreign_keys=ON
            overall_score=50,
            max_score=100,
            status="needs_improvement",
            checks=[],
            passed_checks=[],
            failed_checks=[],
            warnings=[],
            suggestions=[],
            duplicate_matches=[],
        )
        db.add(bad_report)
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # Verify session stays usable after rollback and no bad row persisted
        assert db.query(EvaluationReportRecord).count() == 0
        assert db.query(GameIdeaRecord).count() == 0
    finally:
        db.close()


# ------------------------------------------------------------------------------
# Generation & Evaluation Persistence API Tests
# ------------------------------------------------------------------------------

@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.pop(get_gemini_service, None)


def test_empty_database_history_and_stats(client: TestClient) -> None:
    hist_resp = client.get("/games/history")
    assert hist_resp.status_code == 200
    assert hist_resp.json() == {"total": 0, "limit": 20, "offset": 0, "items": []}

    stats_resp = client.get("/games/history/stats")
    assert stats_resp.status_code == 200
    assert stats_resp.json() == {
        "total_ideas": 0,
        "sample_count": 0,
        "gemini_count": 0,
        "evaluation_count": 0,
        "average_evaluation_score": None,
        "status_counts": {"pass": 0, "needs_improvement": 0, "fail": 0},
    }


def test_generation_persistence_and_failed_generation_not_saved(client: TestClient) -> None:
    # 1. Sample generation persists
    r_sample = client.post(
        "/games/generate",
        json={"genre": "Fantasy", "difficulty": "Easy", "max_players": 2, "provider": "sample"},
    )
    assert r_sample.status_code == 201
    sample_id = r_sample.json()["id"]
    assert isinstance(sample_id, int)
    assert r_sample.json()["created_at"] is not None

    # 2. Successful Gemini generation persists with model and token metadata
    app.dependency_overrides[get_gemini_service] = lambda: _make_mock_gemini_service(
        _valid_idea(title="Solar Vanguard", genre="Sci-Fi")
    )
    r_gemini = client.post(
        "/games/generate",
        json={"genre": "Sci-Fi", "difficulty": "Normal", "max_players": 1, "provider": "gemini"},
    )
    assert r_gemini.status_code == 201
    gemini_body = r_gemini.json()
    assert gemini_body["source"] == "gemini"
    assert gemini_body["ai_model"] == "gemini-3.5-flash-lite"
    assert gemini_body["token_usage"]["total_tokens"] == 240

    # 3. Failed Gemini generation (rate limit) is NOT saved
    def _raise_429(**kw):
        raise errors.APIError(429, {"error": {"message": "Quota exceeded"}})

    app.dependency_overrides[get_gemini_service] = lambda: GeminiGameService(
        api_key="fake-key",
        client=SimpleNamespace(models=SimpleNamespace(generate_content=_raise_429)),
        max_retries=0,
    )
    r_fail = client.post(
        "/games/generate",
        json={"genre": "Mystery", "difficulty": "Hard", "max_players": 1, "provider": "gemini"},
    )
    assert r_fail.status_code == 429

    # Only the 2 successful generations exist
    stats = client.get("/games/history/stats").json()
    assert stats["total_ideas"] == 2
    assert stats["sample_count"] == 1
    assert stats["gemini_count"] == 1


def test_history_pagination_filters_and_ordering(client: TestClient) -> None:
    app.dependency_overrides[get_gemini_service] = lambda: _make_mock_gemini_service(
        _valid_idea(title="Gemini SciFi", genre="Sci-Fi")
    )
    client.post("/games/generate", json={"genre": "Fantasy", "provider": "sample"})
    client.post("/games/generate", json={"genre": "Sci-Fi", "provider": "gemini"})
    client.post("/games/generate", json={"genre": "Sci-Fi", "provider": "sample"})

    # Newest-first + pagination
    page1 = client.get("/games/history?limit=2&offset=0").json()
    assert page1["total"] == 3
    assert len(page1["items"]) == 2
    assert page1["items"][0]["id"] > page1["items"][1]["id"]

    page2 = client.get("/games/history?limit=2&offset=2").json()
    assert page2["total"] == 3
    assert len(page2["items"]) == 1

    # Genre filter
    scifi = client.get("/games/history?genre=sci-fi").json()
    assert scifi["total"] == 2
    assert all(item["genre"] == "Sci-Fi" for item in scifi["items"])

    # Provider filter
    gemini_only = client.get("/games/history?provider=gemini").json()
    assert gemini_only["total"] == 1
    assert gemini_only["items"][0]["source"] == "gemini"


def test_evaluation_persistence_duplicate_detection_and_self_match_exclusion(
    client: TestClient,
) -> None:
    # Persist one idea via mocked Gemini
    idea_payload = _valid_idea(title="Echoes of Kepler", genre="Sci-Fi")
    app.dependency_overrides[get_gemini_service] = lambda: _make_mock_gemini_service(idea_payload)
    gen_resp = client.post(
        "/games/generate",
        json={"genre": "Sci-Fi", "difficulty": "Normal", "max_players": 1, "provider": "gemini"},
    )
    assert gen_resp.status_code == 201
    stored_id = gen_resp.json()["id"]

    # Evaluating the stored idea with its own game_id must NOT self-match as duplicate
    self_eval = client.post(
        "/games/evaluate",
        json={**idea_payload, "game_id": stored_id, "check_duplicates": True},
    )
    assert self_eval.status_code == 200
    self_body = self_eval.json()
    assert self_body["duplicate_matches"] == []
    assert self_body["status"] == "pass"
    assert self_body["overall_score"] == 100
    assert self_body["game_idea_id"] == stored_id
    assert isinstance(self_body["evaluation_id"], int)

    # Evaluating an unsaved duplicate with NO game_id MUST match stored_id
    dup_eval = client.post(
        "/games/evaluate",
        json={**idea_payload, "check_duplicates": True},
    )
    assert dup_eval.status_code == 200
    dup_body = dup_eval.json()
    assert len(dup_body["duplicate_matches"]) == 1
    assert dup_body["duplicate_matches"][0]["matched_id"] == stored_id
    assert dup_body["duplicate_matches"][0]["matched_title"] == "Echoes of Kepler"
    assert dup_body["duplicate_matches"][0]["match_type"] == "exact"

    # Re-evaluating the stored idea again creates a second historical report (no overwrite)
    second_eval = client.post(
        "/games/evaluate",
        json={"game_id": stored_id, "title": "Echoes of Kepler", "check_duplicates": False},
    )
    assert second_eval.status_code == 200
    assert second_eval.json()["status"] == "fail"

    detail = client.get(f"/games/history/{stored_id}")
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["game"]["id"] == stored_id
    assert len(detail_body["evaluations"]) == 2
    assert detail_body["evaluations"][0]["status"] == "fail"
    assert detail_body["evaluations"][1]["status"] == "pass"

    # Real database statistics
    stats = client.get("/games/history/stats").json()
    assert stats["total_ideas"] == 1
    assert stats["gemini_count"] == 1
    assert stats["evaluation_count"] == 3
    assert stats["status_counts"]["pass"] == 1
    assert stats["status_counts"]["needs_improvement"] == 1
    assert stats["status_counts"]["fail"] == 1
    assert isinstance(stats["average_evaluation_score"], float)


def test_history_and_evaluate_invalid_ids(client: TestClient) -> None:
    assert client.get("/games/history/9999").status_code == 404
    assert client.get("/games/history/not-an-int").status_code == 422

    bad_eval = client.post(
        "/games/evaluate",
        json={**_valid_idea(), "game_id": 9999},
    )
    assert bad_eval.status_code == 404
