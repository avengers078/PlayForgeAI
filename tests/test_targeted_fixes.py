"""
Regression tests for the 3 Final Targeted Fixes:
1. Sample generator includes meaningful `target_audience` and passes required_fields evaluation.
2. DB-level partial unique index on `player_feedback(game_idea_id, lower(tester_label))`
   plus safe conflict detection in Alembic migration `0003_feedback_unique_index`.
3. Explicit experiment status transition policy blocking accidental reopening.
"""

from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.api import app
from backend.db.models import GameIdeaRecord, PlayerFeedbackRecord
from backend.main import available_genres, generate_game_idea

PROJECT_ROOT = Path(__file__).resolve().parent.parent
client = TestClient(app)


# ------------------------------------------------------------------------------
# Fix 1: Sample Generator Evaluation Consistency
# ------------------------------------------------------------------------------

@pytest.mark.parametrize("genre", available_genres)
def test_sample_generator_includes_target_audience_for_all_genres(genre: str) -> None:
    idea = generate_game_idea(genre=genre, max_players=2, seed=42)
    assert isinstance(idea.get("target_audience"), str)
    assert len(idea["target_audience"].strip()) >= 10


def test_generated_sample_idea_does_not_fail_evaluation() -> None:
    gen_resp = client.post(
        "/games/generate",
        json={"genre": "Sci-Fi", "difficulty": "Hard", "max_players": 4, "provider": "sample"},
    )
    assert gen_resp.status_code == 201
    game = gen_resp.json()
    assert game["target_audience"]

    eval_resp = client.post(
        "/games/evaluate",
        json={
            "game_id": game["id"],
            "title": game["title"],
            "description": game["description"],
            "genre": game["genre"],
            "difficulty": game["difficulty"],
            "max_players": game["max_players"],
            "setting": game["setting"],
            "core_mechanics": game["core_mechanics"],
            "target_audience": game["target_audience"],
            "check_duplicates": True,
        },
    )
    assert eval_resp.status_code == 200
    report = eval_resp.json()
    assert "required_fields" in report["passed_checks"]
    assert "target_audience_clarity" in report["passed_checks"]
    assert report["status"] != "fail"


# ------------------------------------------------------------------------------
# Fix 2: DB-Level Duplicate Feedback Protection & Safe Migration 0003
# ------------------------------------------------------------------------------

def test_db_partial_unique_index_blocks_case_insensitive_duplicates_and_allows_anonymous(
    isolated_test_db: sessionmaker,
) -> None:
    db: Session = isolated_test_db()
    try:
        game = GameIdeaRecord(
            title="Index Test Game",
            description="Testing DB-level partial unique index enforcement.",
            genre="Sci-Fi",
            difficulty="Normal",
            max_players=1,
            setting="An orbital test station above Mars",
            core_mechanics=["Testing"],
            target_audience="QA testers aged 18+",
            provider="sample",
        )
        db.add(game)
        db.commit()
        db.refresh(game)

        # First labeled feedback succeeds
        db.add(
            PlayerFeedbackRecord(
                game_idea_id=game.id,
                rating=5,
                would_play=True,
                tester_label="AlphaTester",
            )
        )
        db.commit()

        # Case-insensitive duplicate MUST raise IntegrityError at the DB level
        db.add(
            PlayerFeedbackRecord(
                game_idea_id=game.id,
                rating=3,
                would_play=False,
                tester_label="alphatester",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # Multiple anonymous submissions (tester_label=None) MUST remain allowed
        db.add(
            PlayerFeedbackRecord(
                game_idea_id=game.id,
                rating=4,
                would_play=True,
                tester_label=None,
            )
        )
        db.add(
            PlayerFeedbackRecord(
                game_idea_id=game.id,
                rating=2,
                would_play=False,
                tester_label=None,
            )
        )
        db.commit()

        assert db.query(PlayerFeedbackRecord).filter_by(game_idea_id=game.id).count() == 3
    finally:
        db.close()


def test_api_maps_racing_integrity_error_to_409() -> None:
    gen_resp = client.post(
        "/games/generate",
        json={"genre": "Fantasy", "difficulty": "Normal", "max_players": 2, "provider": "sample"},
    )
    game_id = gen_resp.json()["id"]

    # Simulate a race where the pre-check returns False, then INSERT raises IntegrityError
    with (
        patch("backend.db.experiment_repository.ExperimentRepository.has_duplicate_feedback", return_value=False),
        patch(
            "backend.db.experiment_repository.ExperimentRepository.create_feedback",
            side_effect=IntegrityError("INSERT", {}, Exception("UNIQUE constraint failed")),
        ),
    ):
        resp = client.post(
            f"/games/{game_id}/feedback",
            json={"rating": 4, "would_play": True, "tester_label": "RaceUser"},
        )
    assert resp.status_code == 409
    assert "already been submitted" in resp.json()["detail"].lower()


def test_migration_0003_aborts_safely_when_existing_duplicates_exist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "conflict_migration.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)

    # Upgrade to 0002 (before the partial unique index exists)
    command.upgrade(cfg, "0002_experiment_lab")

    engine = create_engine(db_url)
    now = datetime.now(timezone.utc).isoformat()
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO game_ideas (title, genre, difficulty, max_players, setting, core_mechanics, provider, created_at)
                VALUES ('Dup Game', 'Sci-Fi', 'Normal', 1, 'Deep space', '["Exploration"]', 'sample', :now)
                """
            ),
            {"now": now},
        )
        conn.execute(
            text(
                """
                INSERT INTO player_feedback (game_idea_id, rating, would_play, tester_label, created_at)
                VALUES (1, 5, 1, 'TesterA', :now), (1, 3, 0, 'testera', :now)
                """
            ),
            {"now": now},
        )

    # Upgrade to 0003 MUST fail safely and preserve both existing rows
    with pytest.raises(RuntimeError, match="existing duplicate feedback rows"):
        command.upgrade(cfg, "head")

    with engine.connect() as conn:
        row_count = conn.execute(text("SELECT COUNT(*) FROM player_feedback")).scalar_one()
        assert row_count == 2
        indexes = {idx["name"] for idx in inspect(engine).get_indexes("player_feedback")}
        assert "uq_player_feedback_game_tester_lower" not in indexes
    engine.dispose()


# ------------------------------------------------------------------------------
# Fix 3: Experiment Status Transition Policy
# ------------------------------------------------------------------------------

def test_experiment_status_transition_policy() -> None:
    # Create in Draft
    exp = client.post("/experiments", json={"name": "Transition Test", "status": "Draft"}).json()
    exp_id = exp["id"]

    # Idempotent same-status PATCH is allowed
    assert client.patch(f"/experiments/{exp_id}/status", json={"status": "Draft"}).status_code == 200

    # Draft -> Completed is disallowed
    assert client.patch(f"/experiments/{exp_id}/status", json={"status": "Completed"}).status_code == 409

    # Draft -> Running -> Completed succeeds
    assert client.patch(f"/experiments/{exp_id}/status", json={"status": "Running"}).status_code == 200
    assert client.patch(f"/experiments/{exp_id}/status", json={"status": "Completed"}).status_code == 200

    # Reopening Completed -> Running or Draft is blocked
    reopen_running = client.patch(f"/experiments/{exp_id}/status", json={"status": "Running"})
    assert reopen_running.status_code == 409
    assert "allowed transitions" in reopen_running.json()["detail"].lower()
    assert client.patch(f"/experiments/{exp_id}/status", json={"status": "Draft"}).status_code == 409

    # Completed -> Archived succeeds (terminal)
    assert client.patch(f"/experiments/{exp_id}/status", json={"status": "Archived"}).status_code == 200

    # Archived is terminal: cannot move to Draft, Running, or Completed
    for target in ("Draft", "Running", "Completed"):
        blocked = client.patch(f"/experiments/{exp_id}/status", json={"status": target})
        assert blocked.status_code == 409
        assert "terminal" in blocked.json()["detail"].lower()
