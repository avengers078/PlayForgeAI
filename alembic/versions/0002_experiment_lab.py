"""Add experiment lab tables and feedback loop columns.

Revision ID: 0002_experiment_lab
Revises: 0001_initial_schema
Create Date: 2026-12-29
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa


revision: str = "0002_experiment_lab"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "experiments",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("objective", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="Draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_experiments_name", "experiments", ["name"], unique=False)
    op.create_index("ix_experiments_status", "experiments", ["status"], unique=False)
    op.create_index("ix_experiments_created_at", "experiments", ["created_at"], unique=False)

    op.create_table(
        "experiment_variants",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("experiment_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("prompt_template", sa.Text(), nullable=True),
        sa.Column("temperature", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("provider", sa.String(length=20), nullable=False, server_default="sample"),
        sa.Column("model", sa.String(length=100), nullable=True),
        sa.Column("config_snapshot", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["experiment_id"], ["experiments.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("experiment_id", "name", name="uq_experiment_variant_name"),
    )
    op.create_index(
        "ix_experiment_variants_experiment_id",
        "experiment_variants",
        ["experiment_id"],
        unique=False,
    )

    with op.batch_alter_table("game_ideas") as batch_op:
        batch_op.add_column(sa.Column("experiment_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("variant_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("config_snapshot", sa.JSON(), nullable=True))
        batch_op.create_foreign_key(
            "fk_game_ideas_experiment_id", "experiments", ["experiment_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_foreign_key(
            "fk_game_ideas_variant_id", "experiment_variants", ["variant_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_index("ix_game_ideas_experiment_id", ["experiment_id"], unique=False)
        batch_op.create_index("ix_game_ideas_variant_id", ["variant_id"], unique=False)

    with op.batch_alter_table("evaluation_reports") as batch_op:
        batch_op.add_column(sa.Column("experiment_id", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("variant_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            "fk_eval_reports_experiment_id", "experiments", ["experiment_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_foreign_key(
            "fk_eval_reports_variant_id", "experiment_variants", ["variant_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_index("ix_evaluation_reports_experiment_id", ["experiment_id"], unique=False)
        batch_op.create_index("ix_evaluation_reports_variant_id", ["variant_id"], unique=False)

    op.create_table(
        "player_feedback",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("game_idea_id", sa.Integer(), nullable=False),
        sa.Column("experiment_id", sa.Integer(), nullable=True),
        sa.Column("variant_id", sa.Integer(), nullable=True),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("would_play", sa.Boolean(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("tester_label", sa.String(length=80), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("rating >= 1 AND rating <= 5", name="ck_player_feedback_rating_range"),
        sa.ForeignKeyConstraint(["game_idea_id"], ["game_ideas.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["experiment_id"], ["experiments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["variant_id"], ["experiment_variants.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_player_feedback_game_idea_id", "player_feedback", ["game_idea_id"], unique=False)
    op.create_index("ix_player_feedback_experiment_id", "player_feedback", ["experiment_id"], unique=False)
    op.create_index("ix_player_feedback_variant_id", "player_feedback", ["variant_id"], unique=False)
    op.create_index("ix_player_feedback_created_at", "player_feedback", ["created_at"], unique=False)
    op.create_index("ix_player_feedback_exp_variant", "player_feedback", ["experiment_id", "variant_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_player_feedback_exp_variant", table_name="player_feedback")
    op.drop_index("ix_player_feedback_created_at", table_name="player_feedback")
    op.drop_index("ix_player_feedback_variant_id", table_name="player_feedback")
    op.drop_index("ix_player_feedback_experiment_id", table_name="player_feedback")
    op.drop_index("ix_player_feedback_game_idea_id", table_name="player_feedback")
    op.drop_table("player_feedback")

    with op.batch_alter_table("evaluation_reports") as batch_op:
        batch_op.drop_index("ix_evaluation_reports_variant_id")
        batch_op.drop_index("ix_evaluation_reports_experiment_id")
        batch_op.drop_constraint("fk_eval_reports_variant_id", type_="foreignkey")
        batch_op.drop_constraint("fk_eval_reports_experiment_id", type_="foreignkey")
        batch_op.drop_column("variant_id")
        batch_op.drop_column("experiment_id")

    with op.batch_alter_table("game_ideas") as batch_op:
        batch_op.drop_index("ix_game_ideas_variant_id")
        batch_op.drop_index("ix_game_ideas_experiment_id")
        batch_op.drop_constraint("fk_game_ideas_variant_id", type_="foreignkey")
        batch_op.drop_constraint("fk_game_ideas_experiment_id", type_="foreignkey")
        batch_op.drop_column("config_snapshot")
        batch_op.drop_column("variant_id")
        batch_op.drop_column("experiment_id")

    op.drop_index("ix_experiment_variants_experiment_id", table_name="experiment_variants")
    op.drop_table("experiment_variants")

    op.drop_index("ix_experiments_created_at", table_name="experiments")
    op.drop_index("ix_experiments_status", table_name="experiments")
    op.drop_index("ix_experiments_name", table_name="experiments")
    op.drop_table("experiments")
