"""
Automated tests for Module 10: Experiment Lab & Player Feedback Loop.
Uses isolated temporary SQLite databases (provided by `tests/conftest.py`).
"""

import json
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from backend.api import app
from backend.gemini_service import GeminiGameService

client = TestClient(app)


def _create_sample_experiment(name: str = "Sci-Fi Prompt Test") -> dict:
    resp = client.post(
        "/experiments",
        json={
            "name": name,
            "description": "Compare generation variants",
            "objective": "Measure deterministic eval score and real tester rating",
            "status": "Running",
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_experiment_lifecycle_and_variant_snapshots() -> None:
    exp = _create_sample_experiment()
    exp_id = exp["id"]

    listed = client.get("/experiments")
    assert listed.status_code == 200
    assert any(item["id"] == exp_id for item in listed.json())

    # Add variant with config snapshot
    var_resp = client.post(
        f"/experiments/{exp_id}/variants",
        json={
            "name": "Baseline Sample",
            "provider": "sample",
            "temperature": 0.4,
            "prompt_template": "Focus on concise sci-fi hooks.",
        },
    )
    assert var_resp.status_code == 201
    var = var_resp.json()
    assert var["config_snapshot"] == {
        "name": "Baseline Sample",
        "provider": "sample",
        "temperature": 0.4,
        "model": None,
        "prompt_template": "Focus on concise sci-fi hooks.",
    }

    # Duplicate variant name in same experiment returns 409
    dup_var = client.post(
        f"/experiments/{exp_id}/variants",
        json={"name": "Baseline Sample", "provider": "sample", "temperature": 0.7},
    )
    assert dup_var.status_code == 409

    # Mark experiment Completed -> prevents further variant additions
    patch_resp = client.patch(
        f"/experiments/{exp_id}/status",
        json={"status": "Completed"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "Completed"

    locked_var = client.post(
        f"/experiments/{exp_id}/variants",
        json={"name": "Late Variant", "provider": "sample"},
    )
    assert locked_var.status_code == 409


def test_empty_experiment_comparison_uses_null_not_zero() -> None:
    exp = _create_sample_experiment("Empty Experiment")
    exp_id = exp["id"]
    client.post(
        f"/experiments/{exp_id}/variants",
        json={"name": "Variant A", "provider": "sample"},
    )

    comp = client.get(f"/experiments/{exp_id}/comparison")
    assert comp.status_code == 200
    body = comp.json()
    assert body["small_sample_warning"] is True
    v = body["variants"][0]
    assert v["generated_count"] == 0
    assert v["evaluation_count"] == 0
    assert v["average_evaluation_score"] is None
    assert v["feedback_count"] == 0
    assert v["average_rating"] is None
    assert v["would_play_rate"] is None
    assert v["small_sample"] is True


def test_variant_generation_evaluation_feedback_and_comparison() -> None:
    exp = _create_sample_experiment("Full Loop Experiment")
    exp_id = exp["id"]

    v1 = client.post(
        f"/experiments/{exp_id}/variants",
        json={"name": "Sample Baseline", "provider": "sample", "temperature": 0.5},
    ).json()
    v2 = client.post(
        f"/experiments/{exp_id}/variants",
        json={
            "name": "Gemini Structured",
            "provider": "gemini",
            "temperature": 0.8,
            "model": "gemini-2.5-flash",
            "prompt_template": "Design a co-op survival mystery.",
        },
    ).json()

    # 1. Generate & evaluate via sample variant
    gen1 = client.post(
        f"/experiments/{exp_id}/variants/{v1['id']}/generate",
        json={"genre": "Sci-Fi", "difficulty": "Normal", "max_players": 2},
    )
    assert gen1.status_code == 201
    g1 = gen1.json()
    assert g1["game"]["experiment_id"] == exp_id
    assert g1["game"]["variant_id"] == v1["id"]
    assert g1["game"]["config_snapshot"]["name"] == "Sample Baseline"
    assert g1["evaluation"]["game_idea_id"] == g1["game"]["id"]

    # 2. Generate & evaluate via mocked Gemini variant
    mock_payload = {
        "title": "Orbital Beacon",
        "description": "Coordinate with a salvage team to reactivate a failing orbital beacon during a solar storm.",
        "genre": "Sci-Fi",
        "difficulty": "Hard",
        "max_players": 4,
        "setting": "A battered orbital relay station suspended above a turbulent gas giant",
        "core_mechanics": ["Power rerouting", "Co-op repairs", "Thermal management"],
        "target_audience": "Co-op strategy players aged 13+",
    }
    mock_resp = SimpleNamespace(
        text=json.dumps(mock_payload),
        usage_metadata=SimpleNamespace(
            prompt_token_count=100,
            candidates_token_count=160,
            total_token_count=260,
        ),
    )
    mock_client = SimpleNamespace(
        models=SimpleNamespace(generate_content=lambda **kw: mock_resp)
    )
    mock_service = GeminiGameService(
        api_key="fake-key",
        model="gemini-2.5-flash",
        temperature=0.8,
        client=mock_client,
        max_retries=0,
    )

    with patch("backend.experiment_routes._get_gemini_service_for_variant", return_value=mock_service):
        gen2 = client.post(
            f"/experiments/{exp_id}/variants/{v2['id']}/generate",
            json={"genre": "Sci-Fi", "difficulty": "Hard", "max_players": 4},
        )
    assert gen2.status_code == 201
    g2 = gen2.json()
    assert g2["game"]["provider"] == "gemini"
    assert g2["game"]["ai_model"] == "gemini-2.5-flash"
    assert g2["evaluation"]["overall_score"] == 100

    # 3. Submit real player feedback + duplicate policy check
    fb1 = client.post(
        f"/games/{g2['game']['id']}/feedback",
        json={
            "rating": 5,
            "would_play": True,
            "tester_label": "Tester-A",
            "comment": "Strong co-op loop.",
        },
    )
    assert fb1.status_code == 201
    assert fb1.json()["is_real_feedback"] is True
    assert fb1.json()["experiment_id"] == exp_id
    assert fb1.json()["variant_id"] == v2["id"]

    # Duplicate tester_label on same game_id returns 409
    fb_dup = client.post(
        f"/games/{g2['game']['id']}/feedback",
        json={"rating": 3, "would_play": False, "tester_label": "tester-a"},
    )
    assert fb_dup.status_code == 409

    # Anonymous feedback is allowed
    fb_anon = client.post(
        f"/games/{g2['game']['id']}/feedback",
        json={"rating": 3, "would_play": False},
    )
    assert fb_anon.status_code == 201

    # Invalid rating rejected (422)
    assert (
        client.post(
            f"/games/{g2['game']['id']}/feedback",
            json={"rating": 6, "would_play": True},
        ).status_code
        == 422
    )

    # 4. Comparison metrics reflect real data only
    comp = client.get(f"/experiments/{exp_id}/comparison").json()
    by_name = {v["variant_name"]: v for v in comp["variants"]}

    sample_stats = by_name["Sample Baseline"]
    assert sample_stats["generated_count"] == 1
    assert sample_stats["evaluation_count"] == 1
    assert sample_stats["feedback_count"] == 0
    assert sample_stats["average_rating"] is None
    assert sample_stats["would_play_rate"] is None

    gemini_stats = by_name["Gemini Structured"]
    assert gemini_stats["generated_count"] == 1
    assert gemini_stats["evaluation_count"] == 1
    assert gemini_stats["average_evaluation_score"] == 100.0
    assert gemini_stats["feedback_count"] == 2
    assert gemini_stats["average_rating"] == 4.0
    assert gemini_stats["would_play_count"] == 1
    assert gemini_stats["would_play_rate"] == 50.0

    # Feedback listing endpoints
    assert len(client.get(f"/games/{g2['game']['id']}/feedback").json()) == 2
    assert len(client.get(f"/experiments/{exp_id}/feedback").json()) == 2

    # Generation history still works seamlessly
    history = client.get("/games/history").json()
    assert history["total"] == 2


def test_experiment_invalid_ids_and_missing_resources() -> None:
    assert client.get("/experiments/9999").status_code == 404
    assert client.get("/experiments/9999/comparison").status_code == 404
    assert client.get("/experiments/9999/feedback").status_code == 404
    assert client.get("/games/9999/feedback").status_code == 404
    assert (
        client.post(
            "/games/9999/feedback",
            json={"rating": 4, "would_play": True},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/experiments/9999/variants",
            json={"name": "X", "provider": "sample"},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/experiments",
            json={"name": "X"},  # min_length=2
        ).status_code
        == 422
    )
