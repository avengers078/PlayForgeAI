"""
PlayForge AI - SQLAlchemy 2.x ORM Models (Modules 06 & 10)
"""

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db.database import Base, utc_now


class ExperimentRecord(Base):
    """Groups multiple prompt/provider generation variants for comparison."""

    __tablename__ = "experiments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    objective: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="Draft", index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    variants: Mapped[list["ExperimentVariantRecord"]] = relationship(
        "ExperimentVariantRecord",
        back_populates="experiment",
        order_by="ExperimentVariantRecord.id.asc()",
        passive_deletes=True,
    )


class ExperimentVariantRecord(Base):
    """A single reproducible generation variant belonging to an experiment."""

    __tablename__ = "experiment_variants"
    __table_args__ = (
        UniqueConstraint("experiment_id", "name", name="uq_experiment_variant_name"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    experiment_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    prompt_template: Mapped[str | None] = mapped_column(Text, nullable=True)
    temperature: Mapped[float] = mapped_column(Float, nullable=False, default=0.7)
    provider: Mapped[str] = mapped_column(String(20), nullable=False, default="sample")
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    config_snapshot: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    experiment: Mapped[ExperimentRecord] = relationship(
        "ExperimentRecord",
        back_populates="variants",
    )


class GameIdeaRecord(Base):
    """Persisted record of a generated game idea (sample or Gemini)."""

    __tablename__ = "game_ideas"
    __table_args__ = (
        Index("ix_game_ideas_genre_provider", "genre", "provider"),
        Index("ix_game_ideas_created_at_desc", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    genre: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False, default="Normal", index=True)
    max_players: Mapped[int] = mapped_column(Integer, nullable=False)
    setting: Mapped[str] = mapped_column(Text, nullable=False)
    core_mechanics: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    target_audience: Mapped[str | None] = mapped_column(String(200), nullable=True)
    tone: Mapped[str | None] = mapped_column(String(120), nullable=True)
    goal: Mapped[str | None] = mapped_column(Text, nullable=True)
    provider: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    ai_model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    token_usage: Mapped[dict[str, int | None] | None] = mapped_column(JSON, nullable=True)
    experiment_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    variant_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("experiment_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    config_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
    )

    evaluations: Mapped[list["EvaluationReportRecord"]] = relationship(
        "EvaluationReportRecord",
        back_populates="game_idea",
        order_by="EvaluationReportRecord.created_at.desc(), EvaluationReportRecord.id.desc()",
        passive_deletes=True,
    )

    def to_reference_dict(self) -> dict[str, Any]:
        """Convert this record into a read-only dictionary for duplicate detection."""
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "genre": self.genre,
            "difficulty": self.difficulty,
            "max_players": self.max_players,
            "setting": self.setting,
            "core_mechanics": list(self.core_mechanics or []),
            "target_audience": self.target_audience,
            "goal": self.goal,
        }


class EvaluationReportRecord(Base):
    """Persisted historical record of a deterministic evaluation report."""

    __tablename__ = "evaluation_reports"
    __table_args__ = (
        Index("ix_eval_reports_game_created", "game_idea_id", "created_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_idea_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("game_ideas.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    experiment_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    variant_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("experiment_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    overall_score: Mapped[int] = mapped_column(Integer, nullable=False)
    max_score: Mapped[int] = mapped_column(Integer, nullable=False, default=100)
    status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    checks: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    passed_checks: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    failed_checks: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    warnings: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    suggestions: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    duplicate_matches: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        index=True,
    )

    game_idea: Mapped[GameIdeaRecord | None] = relationship(
        "GameIdeaRecord",
        back_populates="evaluations",
    )


class PlayerFeedbackRecord(Base):
    """Real player feedback linked to a generated game idea and optional experiment/variant."""

    __tablename__ = "player_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    game_idea_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("game_ideas.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    experiment_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    variant_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("experiment_variants.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    would_play: Mapped[bool] = mapped_column(Boolean, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    tester_label: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        index=True,
    )

    __table_args__ = (
        CheckConstraint("rating >= 1 AND rating <= 5", name="ck_player_feedback_rating_range"),
        Index("ix_player_feedback_exp_variant", "experiment_id", "variant_id"),
        Index(
            "uq_player_feedback_game_tester_lower",
            "game_idea_id",
            func.lower(tester_label),
            unique=True,
            sqlite_where=tester_label.is_not(None),
            postgresql_where=tester_label.is_not(None),
        ),
    )
