"""Add partial unique index for case-insensitive duplicate feedback prevention.

Revision ID: 0003_feedback_unique_index
Revises: 0002_experiment_lab
Create Date: 2026-12-29
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0003_feedback_unique_index"
down_revision: str | Sequence[str] | None = "0002_experiment_lab"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

INDEX_NAME = "uq_player_feedback_game_tester_lower"


def upgrade() -> None:
    bind = op.get_bind()

    # Safety check: detect pre-existing conflicts BEFORE creating the unique index.
    # Never delete or modify user data automatically.
    conflicts = bind.execute(
        sa.text(
            """
            SELECT game_idea_id, lower(tester_label) AS normalized_label, COUNT(*) AS cnt
            FROM player_feedback
            WHERE tester_label IS NOT NULL
            GROUP BY game_idea_id, lower(tester_label)
            HAVING COUNT(*) > 1
            """
        )
    ).fetchall()

    if conflicts:
        details = ", ".join(
            f"(game_idea_id={row[0]}, tester_label='{row[1]}', count={row[2]})"
            for row in conflicts
        )
        raise RuntimeError(
            "Cannot create unique index uq_player_feedback_game_tester_lower because "
            f"existing duplicate feedback rows were found: {details}. "
            "Resolve these conflicts manually without losing data, then re-run the migration."
        )

    op.execute(
        sa.text(
            f"""
            CREATE UNIQUE INDEX {INDEX_NAME}
            ON player_feedback (game_idea_id, lower(tester_label))
            WHERE tester_label IS NOT NULL
            """
        )
    )


def downgrade() -> None:
    op.execute(sa.text(f"DROP INDEX IF EXISTS {INDEX_NAME}"))
