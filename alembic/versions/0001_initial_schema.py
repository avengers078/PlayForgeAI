"""Initial schema for game_ideas and evaluation_reports.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-29
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial_schema"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "game_ideas",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("genre", sa.String(length=60), nullable=False),
        sa.Column("difficulty", sa.String(length=20), nullable=False),
        sa.Column("max_players", sa.Integer(), nullable=False),
        sa.Column("setting", sa.Text(), nullable=False),
        sa.Column("core_mechanics", sa.JSON(), nullable=False),
        sa.Column("target_audience", sa.String(length=200), nullable=True),
        sa.Column("tone", sa.String(length=120), nullable=True),
        sa.Column("goal", sa.Text(), nullable=True),
        sa.Column("provider", sa.String(length=20), nullable=False),
        sa.Column("ai_model", sa.String(length=100), nullable=True),
        sa.Column("token_usage", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_game_ideas_title", "game_ideas", ["title"], unique=False)
    op.create_index("ix_game_ideas_genre", "game_ideas", ["genre"], unique=False)
    op.create_index("ix_game_ideas_difficulty", "game_ideas", ["difficulty"], unique=False)
    op.create_index("ix_game_ideas_provider", "game_ideas", ["provider"], unique=False)
    op.create_index("ix_game_ideas_genre_provider", "game_ideas", ["genre", "provider"], unique=False)
    op.create_index("ix_game_ideas_created_at_desc", "game_ideas", ["created_at"], unique=False)

    op.create_table(
        "evaluation_reports",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("game_idea_id", sa.Integer(), nullable=True),
        sa.Column("overall_score", sa.Integer(), nullable=False),
        sa.Column("max_score", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=30), nullable=False),
        sa.Column("checks", sa.JSON(), nullable=False),
        sa.Column("passed_checks", sa.JSON(), nullable=False),
        sa.Column("failed_checks", sa.JSON(), nullable=False),
        sa.Column("warnings", sa.JSON(), nullable=False),
        sa.Column("suggestions", sa.JSON(), nullable=False),
        sa.Column("duplicate_matches", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["game_idea_id"], ["game_ideas.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_evaluation_reports_game_idea_id", "evaluation_reports", ["game_idea_id"], unique=False)
    op.create_index("ix_evaluation_reports_status", "evaluation_reports", ["status"], unique=False)
    op.create_index("ix_evaluation_reports_created_at", "evaluation_reports", ["created_at"], unique=False)
    op.create_index("ix_eval_reports_game_created", "evaluation_reports", ["game_idea_id", "created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_eval_reports_game_created", table_name="evaluation_reports")
    op.drop_index("ix_evaluation_reports_created_at", table_name="evaluation_reports")
    op.drop_index("ix_evaluation_reports_status", table_name="evaluation_reports")
    op.drop_index("ix_evaluation_reports_game_idea_id", table_name="evaluation_reports")
    op.drop_table("evaluation_reports")

    op.drop_index("ix_game_ideas_created_at_desc", table_name="game_ideas")
    op.drop_index("ix_game_ideas_genre_provider", table_name="game_ideas")
    op.drop_index("ix_game_ideas_provider", table_name="game_ideas")
    op.drop_index("ix_game_ideas_difficulty", table_name="game_ideas")
    op.drop_index("ix_game_ideas_genre", table_name="game_ideas")
    op.drop_index("ix_game_ideas_title", table_name="game_ideas")
    op.drop_table("game_ideas")
