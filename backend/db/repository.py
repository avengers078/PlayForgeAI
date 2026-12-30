"""
PlayForge AI - Repository / Data-Access Layer
==============================================
All database reads and writes use parameterized SQLAlchemy 2.x ORM queries.
Errors trigger explicit transaction rollback before propagating.
"""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.db.models import EvaluationReportRecord, GameIdeaRecord
from backend.evaluation_service import EvaluationReport


class GameRepository:
    """Data-access layer for game ideas and evaluation report history."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def create_game_idea(
        self,
        *,
        title: str,
        genre: str,
        difficulty: str,
        max_players: int,
        setting: str,
        core_mechanics: list[str],
        provider: str,
        description: str | None = None,
        target_audience: str | None = None,
        tone: str | None = None,
        goal: str | None = None,
        ai_model: str | None = None,
        token_usage: dict[str, int | None] | None = None,
    ) -> GameIdeaRecord:
        record = GameIdeaRecord(
            title=title,
            description=description,
            genre=genre,
            difficulty=difficulty,
            max_players=max_players,
            setting=setting,
            core_mechanics=list(core_mechanics),
            target_audience=target_audience,
            tone=tone,
            goal=goal,
            provider=provider,
            ai_model=ai_model,
            token_usage=token_usage,
        )
        try:
            self.session.add(record)
            self.session.commit()
            self.session.refresh(record)
            return record
        except SQLAlchemyError:
            self.session.rollback()
            raise

    def get_game_idea(self, game_id: int) -> GameIdeaRecord | None:
        stmt = select(GameIdeaRecord).where(GameIdeaRecord.id == game_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def list_game_ideas(
        self,
        *,
        limit: int = 20,
        offset: int = 0,
        genre: str | None = None,
        provider: str | None = None,
    ) -> tuple[list[GameIdeaRecord], int]:
        """Return (records, total_count) ordered newest-first with optional filters."""
        filters = []
        if genre and genre.strip():
            filters.append(func.lower(GameIdeaRecord.genre) == genre.strip().lower())
        if provider and provider.strip():
            filters.append(func.lower(GameIdeaRecord.provider) == provider.strip().lower())

        count_stmt = select(func.count(GameIdeaRecord.id))
        data_stmt = (
            select(GameIdeaRecord)
            .order_by(GameIdeaRecord.created_at.desc(), GameIdeaRecord.id.desc())
            .limit(limit)
            .offset(offset)
        )

        if filters:
            count_stmt = count_stmt.where(*filters)
            data_stmt = data_stmt.where(*filters)

        total = int(self.session.execute(count_stmt).scalar_one() or 0)
        items = list(self.session.execute(data_stmt).scalars().all())
        return items, total

    def get_all_reference_ideas(
        self,
        *,
        exclude_game_id: int | None = None,
    ) -> list[dict[str, Any]]:
        """Read-only fetch of stored ideas for duplicate detection."""
        stmt = select(GameIdeaRecord).order_by(GameIdeaRecord.id.asc())
        if exclude_game_id is not None:
            stmt = stmt.where(GameIdeaRecord.id != exclude_game_id)
        records = self.session.execute(stmt).scalars().all()
        return [record.to_reference_dict() for record in records]

    def create_evaluation_report(
        self,
        report: EvaluationReport,
        *,
        game_idea_id: int | None = None,
    ) -> EvaluationReportRecord:
        record = EvaluationReportRecord(
            game_idea_id=game_idea_id,
            overall_score=report.overall_score,
            max_score=report.max_score,
            status=report.status,
            checks=[check.model_dump() for check in report.checks],
            passed_checks=list(report.passed_checks),
            failed_checks=list(report.failed_checks),
            warnings=list(report.warnings),
            suggestions=list(report.suggestions),
            duplicate_matches=[match.model_dump() for match in report.duplicate_matches],
        )
        try:
            self.session.add(record)
            self.session.commit()
            self.session.refresh(record)
            return record
        except SQLAlchemyError:
            self.session.rollback()
            raise

    def get_evaluations_for_game(self, game_id: int) -> list[EvaluationReportRecord]:
        stmt = (
            select(EvaluationReportRecord)
            .where(EvaluationReportRecord.game_idea_id == game_id)
            .order_by(EvaluationReportRecord.created_at.desc(), EvaluationReportRecord.id.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_stats(self) -> dict[str, Any]:
        """Compute real aggregate statistics directly from the database."""
        total_ideas = int(
            self.session.execute(select(func.count(GameIdeaRecord.id))).scalar_one() or 0
        )

        provider_rows = self.session.execute(
            select(GameIdeaRecord.provider, func.count(GameIdeaRecord.id)).group_by(
                GameIdeaRecord.provider
            )
        ).all()
        provider_counts = {row[0]: int(row[1]) for row in provider_rows}

        evaluation_count = int(
            self.session.execute(select(func.count(EvaluationReportRecord.id))).scalar_one() or 0
        )
        avg_score_raw = self.session.execute(
            select(func.avg(EvaluationReportRecord.overall_score))
        ).scalar_one()
        avg_score = round(float(avg_score_raw), 2) if avg_score_raw is not None else None

        status_rows = self.session.execute(
            select(
                EvaluationReportRecord.status,
                func.count(EvaluationReportRecord.id),
            ).group_by(EvaluationReportRecord.status)
        ).all()
        status_counts = {
            "pass": 0,
            "needs_improvement": 0,
            "fail": 0,
        }
        for eval_status, count in status_rows:
            status_counts[eval_status] = int(count)

        return {
            "total_ideas": total_ideas,
            "sample_count": provider_counts.get("sample", 0),
            "gemini_count": provider_counts.get("gemini", 0),
            "evaluation_count": evaluation_count,
            "average_evaluation_score": avg_score,
            "status_counts": status_counts,
        }
