"""
Automated tests for Module 05: Deterministic AI Content Evaluation Engine.
Covers unit checks, scoring consistency, duplicate detection, benchmark dataset
consistency, and POST /games/evaluate FastAPI integration.
"""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from backend.api import app
from backend.evaluation_service import (
    SCORING_WEIGHTS,
    detect_duplicates,
    evaluate_game_idea,
)
from backend.lesson_02 import DEFAULT_DATA_FILE, load_game_ideas

client = TestClient(app)
BENCHMARK_FILE = Path(__file__).resolve().parent.parent / "data" / "evaluation_benchmark.json"


def _load_reference_dicts() -> list[dict]:
    return [idea.to_dict() for idea in load_game_ideas(DEFAULT_DATA_FILE)]


def _valid_idea() -> dict:
    return {
        "title": "Echoes of Kepler",
        "description": "Pilot a deep-sea probe beneath an alien ocean moon to map ruins and decode lost beacon signals.",
        "genre": "Sci-Fi",
        "difficulty": "Normal",
        "max_players": 1,
        "setting": "A frozen subsurface ocean on Kepler-442b filled with ancient trenches",
        "core_mechanics": ["Sonar exploration", "Acoustic puzzle decoding", "Submersible upgrades"],
        "target_audience": "Exploration and mystery fans aged 12+",
    }


# ------------------------------------------------------------------------------
# Scoring & Check Unit Tests
# ------------------------------------------------------------------------------

def test_scoring_weights_sum_to_100() -> None:
    assert sum(SCORING_WEIGHTS.values()) == 100


def test_valid_idea_scores_100_and_passes() -> None:
    report = evaluate_game_idea(_valid_idea(), reference_ideas=_load_reference_dicts())
    assert report.overall_score == 100
    assert report.max_score == 100
    assert report.status == "pass"
    assert report.failed_checks == []
    assert report.warnings == []
    assert report.duplicate_matches == []
    assert len(report.checks) == len(SCORING_WEIGHTS)
    assert sum(c.score for c in report.checks) == report.overall_score
    assert sum(c.max_score for c in report.checks) == 100
    assert len(report.limitations) >= 1


def test_evaluation_is_deterministic() -> None:
    refs = _load_reference_dicts()
    first = evaluate_game_idea(_valid_idea(), reference_ideas=refs)
    second = evaluate_game_idea(_valid_idea(), reference_ideas=refs)
    assert first.model_dump() == second.model_dump()


def test_incomplete_idea_fails_with_suggestions() -> None:
    incomplete = {"title": "Shadow Protocol", "genre": "Mystery"}
    report = evaluate_game_idea(incomplete, reference_ideas=[])
    assert report.status == "fail"
    assert "required_fields" in report.failed_checks
    assert "description_quality" in report.failed_checks
    assert "player_count_validity" in report.failed_checks
    assert "difficulty_validity" in report.failed_checks
    assert len(report.suggestions) >= 3
    assert sum(c.score for c in report.checks) == report.overall_score


def test_bool_player_count_rejected() -> None:
    idea = _valid_idea()
    idea["max_players"] = True
    report = evaluate_game_idea(idea, reference_ideas=[])
    assert report.status == "fail"
    assert "player_count_validity" in report.failed_checks


def test_vague_description_and_generic_audience_trigger_warnings() -> None:
    idea = _valid_idea()
    idea["description"] = "A fun game with a cool adventure for players."
    idea["target_audience"] = "Everyone"
    report = evaluate_game_idea(idea, reference_ideas=[])
    assert report.status == "needs_improvement"
    assert len(report.warnings) >= 2
    assert report.overall_score < 100
    assert sum(c.score for c in report.checks) == report.overall_score


def test_placeholder_title_and_single_mechanic() -> None:
    idea = _valid_idea()
    idea["title"] = "Untitled"
    idea["core_mechanics"] = ["Jumping"]
    report = evaluate_game_idea(idea, reference_ideas=[])
    assert "title_quality" in report.failed_checks
    assert report.status == "needs_improvement"
    assert any("1 core mechanic" in w for w in report.warnings)


# ------------------------------------------------------------------------------
# Duplicate Detection Tests
# ------------------------------------------------------------------------------

def test_exact_duplicate_detected_with_explanation() -> None:
    refs = _load_reference_dicts()
    dup = _valid_idea()
    dup["title"] = "starbound chronicles!"  # normalized match with Starbound Chronicles
    matches = detect_duplicates(dup, refs)
    assert len(matches) >= 1
    assert matches[0].match_type == "exact"
    assert matches[0].matched_title == "Starbound Chronicles"
    assert matches[0].similarity_score == 1.0
    assert "Starbound Chronicles" in matches[0].reason

    report = evaluate_game_idea(dup, reference_ideas=refs)
    assert "originality_duplicate_check" in report.failed_checks
    assert report.status == "needs_improvement"


def test_near_duplicate_detected_with_explanation() -> None:
    refs = _load_reference_dicts()
    near_dup = {
        "title": "Neon Vault 2098",
        "description": "Lead a stealth squad into a megacorporation vault to steal a memory core in a rain-soaked neon metropolis.",
        "genre": "Cyberpunk",
        "difficulty": "Hard",
        "max_players": 2,
        "setting": "A rain-soaked neon metropolis in 2098",
        "core_mechanics": ["Squad-based tactical stealth", "Vault infiltration"],
        "target_audience": "Tactical stealth players aged 16+",
    }
    matches = detect_duplicates(near_dup, refs)
    assert len(matches) >= 1
    assert matches[0].matched_title == "Neon Vault 2099"
    assert matches[0].match_type == "near"
    assert 0.50 <= matches[0].similarity_score < 0.85


def test_same_genre_non_duplicate_not_flagged() -> None:
    refs = _load_reference_dicts()
    distinct_scifi = _valid_idea()  # Sci-Fi, same genre as Starbound Chronicles
    matches = detect_duplicates(distinct_scifi, refs)
    assert matches == []


# ------------------------------------------------------------------------------
# Benchmark Dataset Consistency Test
# ------------------------------------------------------------------------------

def test_benchmark_dataset_consistency() -> None:
    assert BENCHMARK_FILE.exists()
    cases = json.loads(BENCHMARK_FILE.read_text(encoding="utf-8"))
    refs = _load_reference_dicts()
    assert len(cases) >= 8

    for case in cases:
        report = evaluate_game_idea(case["idea"], reference_ideas=refs)
        assert report.status == case["expected_status"], (
            f"Case '{case['case_id']}' expected '{case['expected_status']}', "
            f"got '{report.status}' (score={report.overall_score}, "
            f"failed={report.failed_checks}, warnings={report.warnings})"
        )
        assert 0 <= report.overall_score <= 100
        assert sum(c.score for c in report.checks) == report.overall_score


# ------------------------------------------------------------------------------
# FastAPI POST /games/evaluate & Regression Tests
# ------------------------------------------------------------------------------

def test_api_evaluate_valid_game() -> None:
    response = client.post("/games/evaluate", json=_valid_idea())
    assert response.status_code == 200
    body = response.json()
    assert body["overall_score"] == 100
    assert body["status"] == "pass"
    assert body["duplicate_matches"] == []


def test_api_evaluate_incomplete_game_returns_report() -> None:
    response = client.post("/games/evaluate", json={"title": "Incomplete Idea"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "fail"
    assert "required_fields" in body["failed_checks"]


def test_api_evaluate_malformed_json_returns_422() -> None:
    response = client.post(
        "/games/evaluate",
        content="{bad json",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 422


def test_api_openapi_includes_evaluate_route() -> None:
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/health" in paths
    assert "/games" in paths
    assert "/games/{game_id}" in paths
    assert "/games/generate" in paths
    assert "/games/evaluate" in paths
