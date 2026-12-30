"""
PlayForge AI - FastAPI REST API Backend (Modules 03–06)
=======================================================
Provides REST endpoints for PlayForge AI – Intelligent Game Content Engine:
- Generation (`sample` and Google `gemini` providers) persisted to SQLite
- Deterministic evaluation with duplicate detection against stored DB ideas
- Generation history, evaluation history, and real database-derived statistics
"""

import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Path, Query, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backend.db.database import get_db, init_db
from backend.db.models import EvaluationReportRecord, GameIdeaRecord
from backend.db.repository import GameRepository
from backend.evaluation_service import EvaluationReport, evaluate_game_idea
from backend.experiment_routes import router as experiment_router
from backend.gemini_service import (
    GeminiConfigurationError,
    GeminiGameService,
    GeminiOutputValidationError,
    GeminiRateLimitError,
    GeminiServiceError,
    GeminiTimeoutError,
)
from backend.lesson_02 import DEFAULT_DATA_FILE, GameIdea, load_game_ideas
from backend.main import (
    app_name as APP_NAME,
    app_tagline as APP_TAGLINE,
    available_genres,
    generate_game_idea,
    max_supported_players,
    min_supported_players,
)

# Load local .env file if present (never overwrites already-set env variables)
load_dotenv()

ENVIRONMENT = os.getenv("PLAYFORGE_ENV", "development")
APP_VERSION = os.getenv("PLAYFORGE_VERSION", "0.7.0")
_raw_cors_origins = os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173",
)
CORS_ORIGINS = [
    origin.strip()
    for origin in _raw_cors_origins.split(",")
    if origin.strip() and origin.strip() != "*"
]

DifficultyLevel = Literal["Easy", "Normal", "Hard"]
ProviderType = Literal["sample", "gemini"]


def is_ai_configured() -> bool:
    """Return True if GEMINI_API_KEY is set in the environment (non-empty)."""
    return bool(os.getenv("GEMINI_API_KEY", "").strip())


def get_gemini_service() -> GeminiGameService:
    """FastAPI dependency returning a GeminiGameService instance (easy to override in tests)."""
    return GeminiGameService()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """
    Initialize SQLite tables automatically in local dev unless disabled.
    In Docker/production, set RUN_AUTO_INIT_DB=false and run `alembic upgrade head`
    explicitly during startup so schema evolution stays strictly migration-driven.
    """
    if os.getenv("RUN_AUTO_INIT_DB", "true").strip().lower() in ("1", "true", "yes"):
        init_db()
    yield


# ==============================================================================
# 1. PYDANTIC SCHEMAS (REQUEST & RESPONSE MODELS)
# ==============================================================================

class HealthResponse(BaseModel):
    status: str
    app_name: str
    tagline: str
    version: str
    environment: str
    ai_provider_configured: bool
    supported_genres: list[str]


class GameIdeaResponse(BaseModel):
    id: int | None = None
    source: ProviderType = "sample"
    title: str
    description: str | None = None
    genre: str
    mode: str
    max_players: int
    difficulty: DifficultyLevel = "Normal"
    tone: str | None = None
    setting: str
    core_mechanic: str
    core_mechanics: list[str] = Field(default_factory=list)
    goal: str | None = None
    target_audience: str | None = None
    ai_model: str | None = None
    token_usage: dict[str, int | None] | None = None
    created_at: datetime | None = None


class GenerateGameRequest(BaseModel):
    genre: str = Field(..., min_length=1, description="Game genre (e.g., Sci-Fi, Fantasy, Mystery).")
    difficulty: DifficultyLevel = Field(
        default="Normal",
        description="Difficulty level: Easy, Normal, or Hard.",
    )
    max_players: int = Field(
        default=1,
        ge=min_supported_players,
        le=max_supported_players,
        description=f"Maximum players ({min_supported_players} to {max_supported_players}).",
    )
    theme: str | None = Field(
        default=None,
        max_length=300,
        description="Optional game description or theme (used by the Gemini provider).",
    )
    provider: ProviderType = Field(
        default="sample",
        description="Generation provider: 'sample' (local demo) or 'gemini' (Google Gemini API).",
    )


class EvaluateGameRequest(BaseModel):
    """
    Request schema for POST /games/evaluate.
    Fields are intentionally optional so the evaluation engine itself can inspect
    incomplete or invalid game ideas and return a detailed EvaluationReport.
    """

    game_id: int | None = Field(
        default=None,
        ge=1,
        description="Optional ID of a stored game idea to associate with this report (excluded from self-match).",
    )
    title: Any = None
    description: Any = None
    genre: Any = None
    difficulty: Any = None
    max_players: Any = None
    setting: Any = None
    core_mechanics: Any = None
    core_mechanic: Any = None
    goal: Any = None
    target_audience: Any = None
    tone: Any = None
    check_duplicates: bool = Field(
        default=True,
        description="Compare the candidate concept against stored database ideas (read-only).",
    )


class StoredEvaluationSummary(BaseModel):
    id: int
    game_idea_id: int | None = None
    overall_score: int
    max_score: int
    status: str
    checks: list[dict[str, Any]]
    passed_checks: list[str]
    failed_checks: list[str]
    warnings: list[str]
    suggestions: list[str]
    duplicate_matches: list[dict[str, Any]]
    created_at: datetime


class GameHistoryListResponse(BaseModel):
    total: int
    limit: int
    offset: int
    items: list[GameIdeaResponse]


class GameHistoryDetailResponse(BaseModel):
    game: GameIdeaResponse
    evaluations: list[StoredEvaluationSummary]


class HistoryStatsResponse(BaseModel):
    total_ideas: int
    sample_count: int
    gemini_count: int
    evaluation_count: int
    average_evaluation_score: float | None
    status_counts: dict[str, int]


# ==============================================================================
# 2. HELPER FUNCTIONS
# ==============================================================================

def _format_mode(max_players: int) -> str:
    if max_players == 1:
        return "Single-Player"
    return f"Multiplayer (Up to {max_players} players)"


def _record_to_response(record: GameIdeaRecord) -> GameIdeaResponse:
    mechanics = list(record.core_mechanics or [])
    primary_mechanic = mechanics[0] if mechanics else ""
    source: ProviderType = "gemini" if record.provider == "gemini" else "sample"
    difficulty: DifficultyLevel = (
        record.difficulty if record.difficulty in ("Easy", "Normal", "Hard") else "Normal"
    )
    return GameIdeaResponse(
        id=record.id,
        source=source,
        title=record.title,
        description=record.description,
        genre=record.genre,
        mode=_format_mode(record.max_players),
        max_players=record.max_players,
        difficulty=difficulty,
        tone=record.tone,
        setting=record.setting,
        core_mechanic=primary_mechanic,
        core_mechanics=mechanics,
        goal=record.goal,
        target_audience=record.target_audience,
        ai_model=record.ai_model,
        token_usage=record.token_usage,
        created_at=record.created_at,
    )


def _eval_record_to_summary(record: EvaluationReportRecord) -> StoredEvaluationSummary:
    return StoredEvaluationSummary(
        id=record.id,
        game_idea_id=record.game_idea_id,
        overall_score=record.overall_score,
        max_score=record.max_score,
        status=record.status,
        checks=list(record.checks or []),
        passed_checks=list(record.passed_checks or []),
        failed_checks=list(record.failed_checks or []),
        warnings=list(record.warnings or []),
        suggestions=list(record.suggestions or []),
        duplicate_matches=list(record.duplicate_matches or []),
        created_at=record.created_at,
    )


def _load_legacy_sample_games() -> list[GameIdeaResponse]:
    """Read-only loader for legacy Lesson 02 data/game_ideas.json."""
    try:
        ideas = load_game_ideas(DEFAULT_DATA_FILE)
    except FileNotFoundError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Sample game data file is missing. Run `backend/lesson_02.py` first.",
        ) from error
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Sample game data file is invalid: {error}",
        ) from error

    return [
        _to_sample_response(idea, game_id=index, difficulty="Normal")
        for index, idea in enumerate(ideas, start=1)
    ]


def _to_sample_response(
    idea: GameIdea,
    game_id: int | None = None,
    difficulty: DifficultyLevel = "Normal",
) -> GameIdeaResponse:
    """Convert a Lesson 02 `GameIdea` object into a sample API response."""
    return GameIdeaResponse(
        id=game_id,
        source="sample",
        title=idea.title,
        description=idea.goal,
        genre=idea.genre,
        mode=idea.get_mode(),
        max_players=idea.max_players,
        difficulty=difficulty,
        tone=idea.tone,
        setting=idea.setting,
        core_mechanic=idea.core_mechanic,
        core_mechanics=[idea.core_mechanic],
        goal=idea.goal,
    )


# ==============================================================================
# 3. FASTAPI APPLICATION & ENDPOINTS
# ==============================================================================

app = FastAPI(
    title=f"{APP_NAME} API",
    description=f"{APP_TAGLINE} — REST API with Gemini, Evaluation & SQLite Persistence.",
    version=APP_VERSION,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type"],
)

app.include_router(experiment_router)


@app.get("/health", response_model=HealthResponse, tags=["System"])
def get_health() -> HealthResponse:
    """Return API health status and non-sensitive application metadata."""
    return HealthResponse(
        status="ok",
        app_name=APP_NAME,
        tagline=APP_TAGLINE,
        version=APP_VERSION,
        environment=ENVIRONMENT,
        ai_provider_configured=is_ai_configured(),
        supported_genres=available_genres,
    )


# Note: Register /games/history* routes BEFORE /games/{game_id} so FastAPI
# does not attempt to parse "history" as an integer game_id.

@app.get("/games/history", response_model=GameHistoryListResponse, tags=["History"])
def list_game_history(
    limit: int = Query(default=20, ge=1, le=100, description="Maximum items to return (1–100)."),
    offset: int = Query(default=0, ge=0, description="Number of items to skip."),
    genre: str | None = Query(default=None, description="Optional case-insensitive genre filter."),
    provider: ProviderType | None = Query(default=None, description="Optional provider filter ('sample' or 'gemini')."),
    db: Session = Depends(get_db),
) -> GameHistoryListResponse:
    """Return persisted game ideas ordered newest-first with pagination and filters."""
    repo = GameRepository(db)
    try:
        items, total = repo.list_game_ideas(
            limit=limit,
            offset=offset,
            genre=genre,
            provider=provider,
        )
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while retrieving generation history.",
        ) from error

    return GameHistoryListResponse(
        total=total,
        limit=limit,
        offset=offset,
        items=[_record_to_response(item) for item in items],
    )


@app.get("/games/history/stats", response_model=HistoryStatsResponse, tags=["History"])
def get_history_stats(db: Session = Depends(get_db)) -> HistoryStatsResponse:
    """Return real database-derived generation and evaluation statistics."""
    repo = GameRepository(db)
    try:
        stats = repo.get_stats()
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while computing history statistics.",
        ) from error

    return HistoryStatsResponse(**stats)


@app.get("/games/history/{game_id}", response_model=GameHistoryDetailResponse, tags=["History"])
def get_game_history_detail(
    game_id: int = Path(..., ge=1, description="Stored game idea ID."),
    db: Session = Depends(get_db),
) -> GameHistoryDetailResponse:
    """Return a stored game idea along with all of its evaluation reports (newest-first)."""
    repo = GameRepository(db)
    try:
        record = repo.get_game_idea(game_id)
        if record is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Stored game idea with id {game_id} was not found.",
            )
        evaluations = repo.get_evaluations_for_game(game_id)
    except HTTPException:
        raise
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while retrieving game history detail.",
        ) from error

    return GameHistoryDetailResponse(
        game=_record_to_response(record),
        evaluations=[_eval_record_to_summary(item) for item in evaluations],
    )


@app.get("/games", response_model=list[GameIdeaResponse], tags=["Games"])
def list_games() -> list[GameIdeaResponse]:
    """Return legacy sample game ideas from `data/game_ideas.json` (read-only)."""
    return _load_legacy_sample_games()


@app.get("/games/{game_id}", response_model=GameIdeaResponse, tags=["Games"])
def get_game_by_id(
    game_id: int = Path(..., ge=1, description="1-based ID of the saved legacy sample idea."),
) -> GameIdeaResponse:
    """Retrieve a single legacy sample game idea by its 1-based ID."""
    games = _load_legacy_sample_games()
    for game in games:
        if game.id == game_id:
            return game

    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=f"Game with id {game_id} was not found.",
    )


@app.post(
    "/games/generate",
    response_model=GameIdeaResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Games"],
)
def generate_game(
    payload: GenerateGameRequest,
    gemini_service: GeminiGameService = Depends(get_gemini_service),
    db: Session = Depends(get_db),
) -> GameIdeaResponse:
    """
    Generate a new game idea using `sample` or `gemini` and persist successful
    results to SQLite. Failed or malformed generations are never saved.
    """
    repo = GameRepository(db)

    if payload.provider == "gemini":
        try:
            result = gemini_service.generate_game_idea(
                genre=payload.genre,
                difficulty=payload.difficulty,
                max_players=payload.max_players,
                theme=payload.theme,
            )
        except GeminiConfigurationError as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(error),
            ) from error
        except GeminiRateLimitError as error:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=str(error),
            ) from error
        except GeminiTimeoutError as error:
            raise HTTPException(
                status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                detail=str(error),
            ) from error
        except GeminiOutputValidationError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(error),
            ) from error
        except GeminiServiceError as error:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=str(error),
            ) from error

        ai_idea = result.idea
        usage_dict = result.usage.model_dump() if result.usage else None
        try:
            saved = repo.create_game_idea(
                title=ai_idea.title,
                description=ai_idea.description,
                genre=ai_idea.genre,
                difficulty=ai_idea.difficulty,
                max_players=ai_idea.max_players,
                setting=ai_idea.setting,
                core_mechanics=ai_idea.core_mechanics,
                target_audience=ai_idea.target_audience,
                provider="gemini",
                ai_model=result.model,
                token_usage=usage_dict,
            )
        except SQLAlchemyError as error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error while saving generated game idea.",
            ) from error

        return _record_to_response(saved)

    # Sample provider (Lesson 01 logic wrapped in Lesson 02 GameIdea)
    try:
        generated_dict = generate_game_idea(
            genre=payload.genre,
            max_players=payload.max_players,
        )
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error),
        ) from error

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
    try:
        saved = repo.create_game_idea(
            title=idea.title,
            description=idea.goal,
            genre=idea.genre,
            difficulty=payload.difficulty,
            max_players=idea.max_players,
            setting=idea.setting,
            core_mechanics=[idea.core_mechanic],
            target_audience=generated_dict.get("target_audience"),
            tone=idea.tone,
            goal=idea.goal,
            provider="sample",
        )
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while saving sample game idea.",
        ) from error

    return _record_to_response(saved)


@app.post(
    "/games/evaluate",
    response_model=EvaluationReport,
    status_code=status.HTTP_200_OK,
    tags=["Evaluation"],
)
def evaluate_game(
    payload: EvaluateGameRequest,
    db: Session = Depends(get_db),
) -> EvaluationReport:
    """
    Evaluate a game idea using deterministic, explainable checks (0–100 score),
    persist the resulting EvaluationReport without overwriting history, and
    check for duplicates against stored database ideas (read-only).
    """
    repo = GameRepository(db)
    target_game_id = payload.game_id

    if target_game_id is not None:
        try:
            existing = repo.get_game_idea(target_game_id)
        except SQLAlchemyError as error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error while verifying game_id.",
            ) from error
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Stored game idea with id {target_game_id} was not found.",
            )

    reference_ideas: list[dict[str, Any]] = []
    if payload.check_duplicates:
        try:
            reference_ideas = repo.get_all_reference_ideas(exclude_game_id=target_game_id)
        except SQLAlchemyError as error:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Database error while loading reference ideas for duplicate detection.",
            ) from error

    idea_data = payload.model_dump(exclude={"check_duplicates", "game_id"})
    report = evaluate_game_idea(
        idea_data,
        reference_ideas=reference_ideas,
        exclude_game_id=target_game_id,
    )

    try:
        saved_report = repo.create_evaluation_report(
            report,
            game_idea_id=target_game_id,
        )
    except SQLAlchemyError as error:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error while saving evaluation report.",
        ) from error

    return report.model_copy(
        update={
            "evaluation_id": saved_report.id,
            "game_idea_id": saved_report.game_idea_id,
        }
    )
