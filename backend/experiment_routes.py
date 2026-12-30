"""
PlayForge AI - Experiment Lab & Player Feedback API Routes (Module 10)
"""

from datetime import datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from backend.db.database import get_db
from backend.db.experiment_repository import ExperimentRepository
from backend.db.models import (
    ExperimentRecord,
    ExperimentVariantRecord,
    PlayerFeedbackRecord,
)
from backend.db.repository import GameRepository
from backend.evaluation_service import EvaluationReport, evaluate_game_idea
from backend.gemini_service import (
    GeminiConfigurationError,
    GeminiGameService,
    GeminiOutputValidationError,
    GeminiRateLimitError,
    GeminiServiceError,
    GeminiTimeoutError,
)
from backend.lesson_02 import GameIdea
from backend.main import (
    generate_game_idea,
    max_supported_players,
    min_supported_players,
)

ExperimentStatus = Literal["Draft", "Running", "Completed", "Archived"]
DifficultyLevel = Literal["Easy", "Normal", "Hard"]
ProviderType = Literal["sample", "gemini"]

# Explicit experiment status transition policy.
# Completed experiments may only be archived; Archived is terminal (no reopening).
ALLOWED_STATUS_TRANSITIONS: dict[ExperimentStatus, frozenset[ExperimentStatus]] = {
    "Draft": frozenset({"Running", "Archived"}),
    "Running": frozenset({"Completed", "Archived"}),
    "Completed": frozenset({"Archived"}),
    "Archived": frozenset(),
}

router = APIRouter(tags=["Experiment Lab"])


def _get_gemini_service_for_variant(
    variant: ExperimentVariantRecord,
) -> GeminiGameService:
    return GeminiGameService(
        model=variant.model,
        temperature=variant.temperature,
    )


# ==============================================================================
# PYDANTIC SCHEMAS
# ==============================================================================

class CreateExperimentRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=1000)
    objective: str | None = Field(default=None, max_length=500)
    status: ExperimentStatus = "Draft"


class UpdateExperimentStatusRequest(BaseModel):
    status: ExperimentStatus


class CreateVariantRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    provider: ProviderType = "sample"
    temperature: float = Field(default=0.7, ge=0.0, le=1.5)
    model: str | None = Field(default=None, max_length=100)
    prompt_template: str | None = Field(default=None, max_length=1500)


class VariantGenerationRequest(BaseModel):
    genre: str = Field(..., min_length=1)
    difficulty: DifficultyLevel = "Normal"
    max_players: int = Field(
        default=1,
        ge=min_supported_players,
        le=max_supported_players,
    )
    theme: str | None = Field(default=None, max_length=300)


class CreateFeedbackRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    would_play: bool
    comment: str | None = Field(default=None, max_length=500)
    tester_label: str | None = Field(default=None, max_length=80)


class VariantResponse(BaseModel):
    id: int
    experiment_id: int
    name: str
    provider: ProviderType
    temperature: float
    model: str | None
    prompt_template: str | None
    config_snapshot: dict[str, Any]
    created_at: datetime


class ExperimentResponse(BaseModel):
    id: int
    name: str
    description: str | None
    objective: str | None
    status: ExperimentStatus
    created_at: datetime
    updated_at: datetime
    variants: list[VariantResponse] = Field(default_factory=list)


class ExperimentIdeaItem(BaseModel):
    id: int
    title: str
    description: str | None
    genre: str
    difficulty: str
    max_players: int
    setting: str
    core_mechanics: list[str]
    target_audience: str | None
    provider: ProviderType
    ai_model: str | None
    token_usage: dict[str, int | None] | None
    experiment_id: int | None
    variant_id: int | None
    config_snapshot: dict[str, Any] | None
    created_at: datetime


class ExperimentDetailResponse(ExperimentResponse):
    generated_ideas: list[ExperimentIdeaItem] = Field(default_factory=list)


class VariantGenerationResponse(BaseModel):
    game: ExperimentIdeaItem
    evaluation: EvaluationReport


class VariantComparisonItem(BaseModel):
    variant_id: int
    variant_name: str
    provider: str
    model: str | None
    temperature: float
    prompt_template: str | None
    config_snapshot: dict[str, Any]
    generated_count: int
    evaluation_count: int
    average_evaluation_score: float | None
    evaluation_status_counts: dict[str, int]
    feedback_count: int
    average_rating: float | None
    would_play_count: int
    would_play_rate: float | None
    small_sample: bool


class ExperimentComparisonResponse(BaseModel):
    experiment_id: int
    experiment_name: str
    status: str
    small_sample_threshold: int
    small_sample_warning: bool
    methodology_note: str
    variants: list[VariantComparisonItem]


class FeedbackResponse(BaseModel):
    id: int
    game_idea_id: int
    experiment_id: int | None
    variant_id: int | None
    rating: int
    would_play: bool
    comment: str | None
    tester_label: str | None
    is_real_feedback: bool = True
    created_at: datetime


# ==============================================================================
# SERIALIZERS
# ==============================================================================

def _serialize_variant(v: ExperimentVariantRecord) -> VariantResponse:
    provider: ProviderType = "gemini" if v.provider == "gemini" else "sample"
    return VariantResponse(
        id=v.id,
        experiment_id=v.experiment_id,
        name=v.name,
        provider=provider,
        temperature=v.temperature,
        model=v.model,
        prompt_template=v.prompt_template,
        config_snapshot=dict(v.config_snapshot or {}),
        created_at=v.created_at,
    )


def _serialize_experiment(exp: ExperimentRecord) -> ExperimentResponse:
    exp_status: ExperimentStatus = (
        exp.status
        if exp.status in ("Draft", "Running", "Completed", "Archived")
        else "Draft"
    )
    return ExperimentResponse(
        id=exp.id,
        name=exp.name,
        description=exp.description,
        objective=exp.objective,
        status=exp_status,
        created_at=exp.created_at,
        updated_at=exp.updated_at,
        variants=[_serialize_variant(v) for v in exp.variants],
    )


def _serialize_feedback(fb: PlayerFeedbackRecord) -> FeedbackResponse:
    return FeedbackResponse(
        id=fb.id,
        game_idea_id=fb.game_idea_id,
        experiment_id=fb.experiment_id,
        variant_id=fb.variant_id,
        rating=fb.rating,
        would_play=fb.would_play,
        comment=fb.comment,
        tester_label=fb.tester_label,
        is_real_feedback=True,
        created_at=fb.created_at,
    )


def _serialize_idea(game) -> ExperimentIdeaItem:
    provider: ProviderType = "gemini" if game.provider == "gemini" else "sample"
    return ExperimentIdeaItem(
        id=game.id,
        title=game.title,
        description=game.description,
        genre=game.genre,
        difficulty=game.difficulty,
        max_players=game.max_players,
        setting=game.setting,
        core_mechanics=list(game.core_mechanics or []),
        target_audience=game.target_audience,
        provider=provider,
        ai_model=game.ai_model,
        token_usage=game.token_usage,
        experiment_id=game.experiment_id,
        variant_id=game.variant_id,
        config_snapshot=game.config_snapshot,
        created_at=game.created_at,
    )


# ==============================================================================
# ENDPOINTS
# ==============================================================================

@router.post(
    "/experiments",
    response_model=ExperimentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_experiment(
    payload: CreateExperimentRequest,
    db: Session = Depends(get_db),
) -> ExperimentResponse:
    repo = ExperimentRepository(db)
    try:
        record = repo.create_experiment(
            name=payload.name,
            description=payload.description,
            objective=payload.objective,
            status=payload.status,
        )
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating experiment.",
        ) from error
    return _serialize_experiment(record)


@router.get("/experiments", response_model=list[ExperimentResponse])
def list_experiments(
    experiment_status: ExperimentStatus | None = Query(default=None, alias="status"),
    db: Session = Depends(get_db),
) -> list[ExperimentResponse]:
    repo = ExperimentRepository(db)
    try:
        items = repo.list_experiments(status=experiment_status)
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while listing experiments.",
        ) from error
    return [_serialize_experiment(exp) for exp in items]


@router.get("/experiments/{experiment_id}", response_model=ExperimentDetailResponse)
def get_experiment_detail(
    experiment_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> ExperimentDetailResponse:
    repo = ExperimentRepository(db)
    exp = repo.get_experiment(experiment_id)
    if exp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} was not found.",
        )
    games = repo.list_games_for_experiment(experiment_id)
    base = _serialize_experiment(exp)
    return ExperimentDetailResponse(
        **base.model_dump(),
        generated_ideas=[_serialize_idea(g) for g in games],
    )


@router.patch("/experiments/{experiment_id}/status", response_model=ExperimentResponse)
def update_experiment_status(
    payload: UpdateExperimentStatusRequest,
    experiment_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> ExperimentResponse:
    repo = ExperimentRepository(db)
    exp = repo.get_experiment(experiment_id)
    if exp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} was not found.",
        )

    current_status: ExperimentStatus = (
        exp.status
        if exp.status in ALLOWED_STATUS_TRANSITIONS
        else "Draft"
    )
    if payload.status == current_status:
        return _serialize_experiment(exp)

    allowed_next = ALLOWED_STATUS_TRANSITIONS[current_status]
    if payload.status not in allowed_next:
        allowed_label = ", ".join(sorted(allowed_next)) if allowed_next else "none (terminal status)"
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"Cannot transition experiment from '{current_status}' to '{payload.status}'. "
                f"Allowed transitions: {allowed_label}."
            ),
        )

    try:
        updated = repo.update_experiment_status(exp, status=payload.status)
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while updating experiment status.",
        ) from error
    return _serialize_experiment(updated)


@router.post(
    "/experiments/{experiment_id}/variants",
    response_model=VariantResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_variant(
    payload: CreateVariantRequest,
    experiment_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> VariantResponse:
    repo = ExperimentRepository(db)
    exp = repo.get_experiment(experiment_id)
    if exp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} was not found.",
        )
    if exp.status in ("Completed", "Archived"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot modify variants of a {exp.status} experiment.",
        )
    try:
        variant = repo.create_variant(
            experiment_id=experiment_id,
            name=payload.name,
            provider=payload.provider,
            temperature=payload.temperature,
            model=payload.model,
            prompt_template=payload.prompt_template,
        )
    except IntegrityError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Variant name '{payload.name.strip()}' already exists in this experiment.",
        ) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while creating variant.",
        ) from error
    return _serialize_variant(variant)


@router.post(
    "/experiments/{experiment_id}/variants/{variant_id}/generate",
    response_model=VariantGenerationResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_for_variant(
    payload: VariantGenerationRequest,
    experiment_id: int = Path(..., ge=1),
    variant_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> VariantGenerationResponse:
    exp_repo = ExperimentRepository(db)
    game_repo = GameRepository(db)

    exp = exp_repo.get_experiment(experiment_id)
    if exp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} was not found.",
        )
    if exp.status in ("Completed", "Archived"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot generate new ideas in a {exp.status} experiment.",
        )

    variant = exp_repo.get_variant(experiment_id, variant_id)
    if variant is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Variant {variant_id} was not found in experiment {experiment_id}.",
        )

    # Generate using the variant's configured provider (no silent fallback)
    if variant.provider == "gemini":
        service = _get_gemini_service_for_variant(variant)
        try:
            result = service.generate_game_idea(
                genre=payload.genre,
                difficulty=payload.difficulty,
                max_players=payload.max_players,
                theme=payload.theme,
                system_instruction=variant.prompt_template,
            )
        except GeminiConfigurationError as error:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(error)) from error
        except GeminiRateLimitError as error:
            raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(error)) from error
        except GeminiTimeoutError as error:
            raise HTTPException(status_code=status.HTTP_504_GATEWAY_TIMEOUT, detail=str(error)) from error
        except (GeminiOutputValidationError, GeminiServiceError) as error:
            raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(error)) from error

        ai_idea = result.idea
        idea_kwargs: dict[str, Any] = {
            "title": ai_idea.title,
            "description": ai_idea.description,
            "genre": ai_idea.genre,
            "difficulty": ai_idea.difficulty,
            "max_players": ai_idea.max_players,
            "setting": ai_idea.setting,
            "core_mechanics": ai_idea.core_mechanics,
            "target_audience": ai_idea.target_audience,
            "provider": "gemini",
            "ai_model": result.model,
            "token_usage": result.usage.model_dump() if result.usage else None,
        }
    else:
        try:
            generated_dict = generate_game_idea(
                genre=payload.genre,
                max_players=payload.max_players,
            )
        except ValueError as error:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from error

        idea = GameIdea.from_dict(
            {
                "title": generated_dict["title"],
                "genre": generated_dict["genre"],
                "max_players": generated_dict["max_players"],
                "setting": generated_dict["setting"],
                "core_mechanic": generated_dict["core_mechanic"],
                "goal": generated_dict["goal"],
                "tone": generated_dict["tone"],
            }
        )
        idea_kwargs = {
            "title": idea.title,
            "description": idea.goal,
            "genre": idea.genre,
            "difficulty": payload.difficulty,
            "max_players": idea.max_players,
            "setting": idea.setting,
            "core_mechanics": [idea.core_mechanic],
            "target_audience": generated_dict.get("target_audience"),
            "tone": idea.tone,
            "goal": idea.goal,
            "provider": "sample",
        }

    # Evaluate against existing stored ideas (read-only) before persisting
    reference_ideas = game_repo.get_all_reference_ideas()
    report = evaluate_game_idea(idea_kwargs, reference_ideas=reference_ideas)

    try:
        saved_game, saved_eval = exp_repo.save_variant_generation_and_evaluation(
            experiment_id=experiment_id,
            variant=variant,
            idea_kwargs=idea_kwargs,
            report=report,
        )
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while saving variant generation and evaluation.",
        ) from error

    return VariantGenerationResponse(
        game=_serialize_idea(saved_game),
        evaluation=report.model_copy(
            update={"evaluation_id": saved_eval.id, "game_idea_id": saved_game.id}
        ),
    )


@router.get(
    "/experiments/{experiment_id}/comparison",
    response_model=ExperimentComparisonResponse,
)
def get_experiment_comparison(
    experiment_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> ExperimentComparisonResponse:
    repo = ExperimentRepository(db)
    exp = repo.get_experiment(experiment_id)
    if exp is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} was not found.",
        )
    data = repo.get_experiment_comparison(exp)
    return ExperimentComparisonResponse(**data)


@router.post(
    "/games/{game_id}/feedback",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_player_feedback(
    payload: CreateFeedbackRequest,
    game_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> FeedbackResponse:
    exp_repo = ExperimentRepository(db)
    game_repo = GameRepository(db)

    game = game_repo.get_game_idea(game_id)
    if game is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stored game idea {game_id} was not found.",
        )

    if payload.tester_label and payload.tester_label.strip():
        if exp_repo.has_duplicate_feedback(
            game_idea_id=game_id,
            tester_label=payload.tester_label,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Feedback from this tester label has already been submitted for this game idea.",
            )

    try:
        saved = exp_repo.create_feedback(
            game=game,
            rating=payload.rating,
            would_play=payload.would_play,
            comment=payload.comment,
            tester_label=payload.tester_label,
        )
    except IntegrityError as error:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Feedback from this tester label has already been submitted for this game idea.",
        ) from error
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while saving player feedback.",
        ) from error
    return _serialize_feedback(saved)


@router.get("/games/{game_id}/feedback", response_model=list[FeedbackResponse])
def list_game_feedback(
    game_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> list[FeedbackResponse]:
    game_repo = GameRepository(db)
    if game_repo.get_game_idea(game_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Stored game idea {game_id} was not found.",
        )
    items = ExperimentRepository(db).list_feedback_for_game(game_id)
    return [_serialize_feedback(item) for item in items]


@router.get(
    "/experiments/{experiment_id}/feedback",
    response_model=list[FeedbackResponse],
)
def list_experiment_feedback(
    experiment_id: int = Path(..., ge=1),
    db: Session = Depends(get_db),
) -> list[FeedbackResponse]:
    exp_repo = ExperimentRepository(db)
    if exp_repo.get_experiment(experiment_id) is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Experiment {experiment_id} was not found.",
        )
    items = exp_repo.list_feedback_for_experiment(experiment_id)
    return [_serialize_feedback(item) for item in items]
