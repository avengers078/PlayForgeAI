"""
Automated verification for Alembic migrations on an isolated temporary SQLite database.
Never modifies or deletes any user/development database.
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _make_alembic_config(db_url: str) -> Config:
    cfg = Config(str(PROJECT_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(PROJECT_ROOT / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_upgrade_downgrade_cycle(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "alembic_test.db"
    db_url = f"sqlite:///{db_file}"
    monkeypatch.setenv("DATABASE_URL", db_url)

    cfg = _make_alembic_config(db_url)

    # 1. Upgrade to head
    command.upgrade(cfg, "head")

    engine = create_engine(db_url)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert "game_ideas" in tables
    assert "evaluation_reports" in tables
    assert "experiments" in tables
    assert "experiment_variants" in tables
    assert "player_feedback" in tables
    assert "alembic_version" in tables

    game_indexes = {idx["name"] for idx in inspector.get_indexes("game_ideas")}
    assert "ix_game_ideas_genre_provider" in game_indexes
    assert "ix_game_ideas_created_at_desc" in game_indexes

    eval_fks = {fk["referred_table"]: fk for fk in inspector.get_foreign_keys("evaluation_reports")}
    assert set(eval_fks.keys()) == {"game_ideas", "experiments", "experiment_variants"}
    assert eval_fks["game_ideas"]["options"].get("ondelete") == "SET NULL"

    # 2. Downgrade to base
    command.downgrade(cfg, "base")
    inspector = inspect(engine)
    tables_after_down = set(inspector.get_table_names())
    assert "game_ideas" not in tables_after_down
    assert "evaluation_reports" not in tables_after_down
    assert "experiments" not in tables_after_down
    assert "player_feedback" not in tables_after_down

    # 3. Re-upgrade cleanly
    command.upgrade(cfg, "head")
    inspector = inspect(engine)
    tables_after_reup = set(inspector.get_table_names())
    assert "game_ideas" in tables_after_reup
    assert "evaluation_reports" in tables_after_reup
    assert "experiments" in tables_after_reup
    assert "player_feedback" in tables_after_reup
    engine.dispose()
