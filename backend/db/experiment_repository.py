"""
PlayForge AI - Experiment Lab & Player Feedback Repository (Module 10)
"""

from typing import Any

from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.db.database import utc_now
from backend.db.models import (
    EvaluationReportRecord,
    ExperimentRecord,
    ExperimentVariantRecord,
    GameIdeaRecord,
    PlayerFeedbackRecord,
)
from backend.evaluation_service import EvaluationReport

SMALL_SAMPLE_THRESHOLD = 10


class ExperimentRepository:
    """Data-access layer for experiments, variants, comparisons, and player feedback."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def create_experiment(
        self,
        *,
        name: str,
        description: str | None = None,
        objective: str | None = None,
        status: str = "Draft",
    ) -> ExperimentRecord:
        record = ExperimentRecord(
            name=name.strip(),
            description=description.strip() if description and description.strip() else None,
            objective=objective.strip() if objective and objective.strip() else None,
            status=status,
        )
        try:
            self.session.add(record)
            self.session.commit()
            self.session.refresh(record)
            return record
        except SQLAlchemyError:
            self.session.rollback()
            raise

    def list_experiments(self, *, status: str | None = None) -> list[ExperimentRecord]:
        stmt = select(ExperimentRecord).order_by(
            ExperimentRecord.created_at.desc(), ExperimentRecord.id.desc()
        )
        if status and status.strip():
            stmt = stmt.where(func.lower(ExperimentRecord.status) == status.strip().lower())
        return list(self.session.execute(stmt).scalars().all())

    def get_experiment(self, experiment_id: int) -> ExperimentRecord | None:
        stmt = select(ExperimentRecord).where(ExperimentRecord.id == experiment_id)
        return self.session.execute(stmt).scalar_one_or_none()

    def update_experiment_status(
        self, experiment: ExperimentRecord, *, status: str
    ) -> ExperimentRecord:
        experiment.status = status
        experiment.updated_at = utc_now()
        try:
            self.session.commit()
            self.session.refresh(experiment)
            return experiment
        except SQLAlchemyError:
            self.session.rollback()
            raise

    def create_variant(
        self,
        *,
        experiment_id: int,
        name: str,
        provider: str,
        temperature: float = 0.7,
        model: str | None = None,
        prompt_template: str | None = None,
    ) -> ExperimentVariantRecord:
        clean_name = name.strip()
        clean_prompt = (
            prompt_template.strip()
            if prompt_template and prompt_template.strip()
            else None
        )
        clean_model = model.strip() if model and model.strip() else None
        snapshot: dict[str, Any] = {
            "name": clean_name,
            "provider": provider,
            "temperature": temperature,
            "model": clean_model,
            "prompt_template": clean_prompt,
        }
        record = ExperimentVariantRecord(
            experiment_id=experiment_id,
            name=clean_name,
            prompt_template=clean_prompt,
            temperature=temperature,
            provider=provider,
            model=clean_model,
            config_snapshot=snapshot,
        )
        try:
            self.session.add(record)
            self.session.commit()
            self.session.refresh(record)
            return record
        except SQLAlchemyError:
            self.session.rollback()
            raise

    def get_variant(
        self, experiment_id: int, variant_id: int
    ) -> ExperimentVariantRecord | None:
        stmt = select(ExperimentVariantRecord).where(
            ExperimentVariantRecord.id == variant_id,
            ExperimentVariantRecord.experiment_id == experiment_id,
        )
        return self.session.execute(stmt).scalar_one_or_none()

    def save_variant_generation_and_evaluation(
        self,
        *,
        experiment_id: int,
        variant: ExperimentVariantRecord,
        idea_kwargs: dict[str, Any],
        report: EvaluationReport,
    ) -> tuple[GameIdeaRecord, EvaluationReportRecord]:
        """Atomically persist a generated idea and its linked evaluation report."""
        game = GameIdeaRecord(
            **idea_kwargs,
            experiment_id=experiment_id,
            variant_id=variant.id,
            config_snapshot=dict(variant.config_snapshot or {}),
        )
        try:
            self.session.add(game)
            self.session.flush()  # obtain game.id before inserting evaluation

            eval_record = EvaluationReportRecord(
                game_idea_id=game.id,
                experiment_id=experiment_id,
                variant_id=variant.id,
                overall_score=report.overall_score,
                max_score=report.max_score,
                status=report.status,
                checks=[c.model_dump() for c in report.checks],
                passed_checks=list(report.passed_checks),
                failed_checks=list(report.failed_checks),
                warnings=list(report.warnings),
                suggestions=list(report.suggestions),
                duplicate_matches=[m.model_dump() for m in report.duplicate_matches],
            )
            self.session.add(eval_record)
            self.session.commit()
            self.session.refresh(game)
            self.session.refresh(eval_record)
            return game, eval_record
        except SQLAlchemyError:
            self.session.rollback()
            raise

    def list_games_for_experiment(self, experiment_id: int) -> list[GameIdeaRecord]:
        stmt = (
            select(GameIdeaRecord)
            .where(GameIdeaRecord.experiment_id == experiment_id)
            .order_by(GameIdeaRecord.created_at.desc(), GameIdeaRecord.id.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def has_duplicate_feedback(self, *, game_idea_id: int, tester_label: str) -> bool:
        stmt = select(func.count(PlayerFeedbackRecord.id)).where(
            PlayerFeedbackRecord.game_idea_id == game_idea_id,
            func.lower(PlayerFeedbackRecord.tester_label) == tester_label.strip().lower(),
        )
        return int(self.session.execute(stmt).scalar_one() or 0) > 0

    def create_feedback(
        self,
        *,
        game: GameIdeaRecord,
        rating: int,
        would_play: bool,
        comment: str | None = None,
        tester_label: str | None = None,
    ) -> PlayerFeedbackRecord:
        record = PlayerFeedbackRecord(
            game_idea_id=game.id,
            experiment_id=game.experiment_id,
            variant_id=game.variant_id,
            rating=rating,
            would_play=would_play,
            comment=comment.strip() if comment and comment.strip() else None,
            tester_label=(
                tester_label.strip() if tester_label and tester_label.strip() else None
            ),
        )
        try:
            self.session.add(record)
            self.session.commit()
            self.session.refresh(record)
            return record
        except SQLAlchemyError:
            self.session.rollback()
            raise

    def list_feedback_for_game(self, game_idea_id: int) -> list[PlayerFeedbackRecord]:
        stmt = (
            select(PlayerFeedbackRecord)
            .where(PlayerFeedbackRecord.game_idea_id == game_idea_id)
            .order_by(PlayerFeedbackRecord.created_at.desc(), PlayerFeedbackRecord.id.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def list_feedback_for_experiment(
        self, experiment_id: int
    ) -> list[PlayerFeedbackRecord]:
        stmt = (
            select(PlayerFeedbackRecord)
            .where(PlayerFeedbackRecord.experiment_id == experiment_id)
            .order_by(PlayerFeedbackRecord.created_at.desc(), PlayerFeedbackRecord.id.desc())
        )
        return list(self.session.execute(stmt).scalars().all())

    def get_experiment_comparison(self, experiment: ExperimentRecord) -> dict[str, Any]:
        """Compute real, sample-size-labeled comparison metrics per variant."""
        variants_summary: list[dict[str, Any]] = []
        any_small_sample = False

        for variant in experiment.variants:
            generated_count = int(
                self.session.execute(
                    select(func.count(GameIdeaRecord.id)).where(
                        GameIdeaRecord.experiment_id == experiment.id,
                        GameIdeaRecord.variant_id == variant.id,
                    )
                ).scalar_one()
                or 0
            )

            eval_count = int(
                self.session.execute(
                    select(func.count(EvaluationReportRecord.id)).where(
                        EvaluationReportRecord.experiment_id == experiment.id,
                        EvaluationReportRecord.variant_id == variant.id,
                    )
                ).scalar_one()
                or 0
            )
            avg_eval_raw = self.session.execute(
                select(func.avg(EvaluationReportRecord.overall_score)).where(
                    EvaluationReportRecord.experiment_id == experiment.id,
                    EvaluationReportRecord.variant_id == variant.id,
                )
            ).scalar_one()
            avg_eval = round(float(avg_eval_raw), 2) if avg_eval_raw is not None else None

            status_rows = self.session.execute(
                select(
                    EvaluationReportRecord.status,
                    func.count(EvaluationReportRecord.id),
                )
                .where(
                    EvaluationReportRecord.experiment_id == experiment.id,
                    EvaluationReportRecord.variant_id == variant.id,
                )
                .group_by(EvaluationReportRecord.status)
            ).all()
            status_counts = {"pass": 0, "needs_improvement": 0, "fail": 0}
            for s, c in status_rows:
                status_counts[s] = int(c)

            fb_count = int(
                self.session.execute(
                    select(func.count(PlayerFeedbackRecord.id)).where(
                        PlayerFeedbackRecord.experiment_id == experiment.id,
                        PlayerFeedbackRecord.variant_id == variant.id,
                    )
                ).scalar_one()
                or 0
            )
            avg_rating_raw = self.session.execute(
                select(func.avg(PlayerFeedbackRecord.rating)).where(
                    PlayerFeedbackRecord.experiment_id == experiment.id,
                    PlayerFeedbackRecord.variant_id == variant.id,
                )
            ).scalar_one()
            avg_rating = round(float(avg_rating_raw), 2) if avg_rating_raw is not None else None

            would_play_count = int(
                self.session.execute(
                    select(func.count(PlayerFeedbackRecord.id)).where(
                        PlayerFeedbackRecord.experiment_id == experiment.id,
                        PlayerFeedbackRecord.variant_id == variant.id,
                        PlayerFeedbackRecord.would_play.is_(True),
                    )
                ).scalar_one()
                or 0
            )
            would_play_rate = (
                round((would_play_count / fb_count) * 100.0, 1)
                if fb_count > 0
                else None
            )

            small_sample = generated_count < SMALL_SAMPLE_THRESHOLD or fb_count < SMALL_SAMPLE_THRESHOLD
            if small_sample:
                any_small_sample = True

            variants_summary.append(
                {
                    "variant_id": variant.id,
                    "variant_name": variant.name,
                    "provider": variant.provider,
                    "model": variant.model,
                    "temperature": variant.temperature,
                    "prompt_template": variant.prompt_template,
                    "config_snapshot": variant.config_snapshot,
                    "generated_count": generated_count,
                    "evaluation_count": eval_count,
                    "average_evaluation_score": avg_eval,
                    "evaluation_status_counts": status_counts,
                    "feedback_count": fb_count,
                    "average_rating": avg_rating,
                    "would_play_count": would_play_count,
                    "would_play_rate": would_play_rate,
                    "small_sample": small_sample,
                }
            )

        return {
            "experiment_id": experiment.id,
            "experiment_name": experiment.name,
            "status": experiment.status,
            "small_sample_threshold": SMALL_SAMPLE_THRESHOLD,
            "small_sample_warning": any_small_sample,
            "methodology_note": (
                "Automated evaluation scores and human player feedback are reported separately "
                "with explicit sample sizes. Small samples are descriptive only and do not "
                "establish statistical significance."
            ),
            "variants": variants_summary,
        }
