"""
PlayForge AI - Module 05: Deterministic AI Content Evaluation Engine
==================================================================
Evaluates game ideas using transparent, deterministic, rule-based checks.

Important scope note / limitations:
- These checks verify structural completeness, constraint validity, basic text
  quality heuristics, and textual similarity against existing concepts.
- They do NOT evaluate actual player fun, narrative originality at a semantic
  level, artistic direction, or real-world market/engagement performance.
"""

import re
from difflib import SequenceMatcher
from typing import Any, Literal

from pydantic import BaseModel, Field

from backend.main import (
    available_genres,
    max_supported_players,
    min_supported_players,
)

# ==============================================================================
# 1. CONSTANTS & DOCUMENTED SCORING WEIGHTS (TOTAL = 100)
# ==============================================================================

ALLOWED_DIFFICULTIES = ("Easy", "Normal", "Hard")

SCORING_WEIGHTS: dict[str, int] = {
    "required_fields": 20,
    "title_quality": 10,
    "description_quality": 15,
    "genre_consistency": 10,
    "difficulty_validity": 5,
    "player_count_validity": 10,
    "setting_completeness": 10,
    "core_mechanics_completeness": 10,
    "target_audience_clarity": 5,
    "originality_duplicate_check": 5,
}
assert sum(SCORING_WEIGHTS.values()) == 100, "Scoring weights must sum to 100."

CRITICAL_CHECK_IDS = frozenset(
    {"required_fields", "player_count_validity", "difficulty_validity"}
)

PASS_SCORE_THRESHOLD = 80
FAIL_SCORE_THRESHOLD = 50

# Duplicate detection thresholds
EXACT_DUPLICATE_THRESHOLD = 0.85
NEAR_DUPLICATE_THRESHOLD = 0.50
TITLE_SIMILARITY_WEIGHT = 0.45
CONTENT_JACCARD_WEIGHT = 0.55

STOPWORDS = frozenset(
    {
        "a", "an", "and", "are", "as", "at", "be", "before", "by", "for", "from",
        "in", "into", "is", "it", "of", "on", "or", "out", "the", "this", "to",
        "up", "with",
    }
)

PLACEHOLDER_TITLES = frozenset(
    {
        "test", "game", "untitled", "tbd", "todo", "sample", "draft", "new game",
        "placeholder", "example", "my game",
    }
)

VAGUE_PHRASES = (
    "fun game",
    "cool game",
    "good game",
    "great game",
    "nice game",
    "something fun",
    "cool adventure",
    "epic adventure",
    "exciting game",
    "lorem ipsum",
)

GENERIC_AUDIENCES = frozenset(
    {"everyone", "anyone", "all", "gamers", "people", "players", "users", "kids and adults"}
)

REQUIRED_FIELDS = (
    "title",
    "description",
    "genre",
    "difficulty",
    "max_players",
    "setting",
    "core_mechanics",
    "target_audience",
)

EVALUATION_LIMITATIONS = [
    "Deterministic checks cannot judge subjective creativity, fun, balance, or emotional resonance.",
    "Duplicate detection uses normalized text and token overlap; it does not detect semantic paraphrases using embeddings.",
    "Scores reflect structural completeness and constraint compliance, not predicted player engagement or commercial success.",
]


# ==============================================================================
# 2. PYDANTIC MODELS
# ==============================================================================

CheckStatus = Literal["pass", "warn", "fail"]
EvaluationStatus = Literal["pass", "needs_improvement", "fail"]


class CheckResult(BaseModel):
    check_id: str
    name: str
    status: CheckStatus
    score: int
    max_score: int
    message: str
    suggestion: str | None = None


class DuplicateMatch(BaseModel):
    matched_id: int | None = None
    matched_title: str
    matched_genre: str | None = None
    match_type: Literal["exact", "near"]
    similarity_score: float = Field(..., ge=0.0, le=1.0)
    title_similarity: float = Field(..., ge=0.0, le=1.0)
    content_similarity: float = Field(..., ge=0.0, le=1.0)
    reason: str


class EvaluationReport(BaseModel):
    evaluation_id: int | None = None
    game_idea_id: int | None = None
    overall_score: int = Field(..., ge=0, le=100)
    max_score: int = 100
    status: EvaluationStatus
    checks: list[CheckResult]
    passed_checks: list[str]
    failed_checks: list[str]
    warnings: list[str]
    suggestions: list[str]
    duplicate_matches: list[DuplicateMatch] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=lambda: list(EVALUATION_LIMITATIONS))


# ==============================================================================
# 3. TEXT NORMALIZATION & SIMILARITY HELPERS
# ==============================================================================

def normalize_text(text: str) -> str:
    """Lowercase text, strip punctuation, and collapse whitespace."""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def tokenize(text: str) -> set[str]:
    """Return meaningful lowercase tokens excluding common stopwords."""
    normalized = normalize_text(text)
    if not normalized:
        return set()
    return {tok for tok in normalized.split() if tok not in STOPWORDS and len(tok) > 1}


def jaccard_similarity(tokens_a: set[str], tokens_b: set[str]) -> float:
    """Compute Jaccard similarity |A ∩ B| / |A ∪ B| between two token sets."""
    if not tokens_a or not tokens_b:
        return 0.0
    union = tokens_a | tokens_b
    if not union:
        return 0.0
    return len(tokens_a & tokens_b) / len(union)


def sequence_similarity(text_a: str, text_b: str) -> float:
    """Compute normalized character-level similarity using SequenceMatcher."""
    norm_a = normalize_text(text_a)
    norm_b = normalize_text(text_b)
    if not norm_a or not norm_b:
        return 0.0
    return SequenceMatcher(None, norm_a, norm_b).ratio()


def _extract_mechanics_list(idea: dict[str, Any]) -> list[str]:
    """Support both `core_mechanics` (list[str]) and legacy `core_mechanic` (str)."""
    raw_list = idea.get("core_mechanics")
    if isinstance(raw_list, list):
        return [item.strip() for item in raw_list if isinstance(item, str) and item.strip()]

    raw_single = idea.get("core_mechanic")
    if isinstance(raw_single, str) and raw_single.strip():
        return [raw_single.strip()]

    return []


def _extract_description_text(idea: dict[str, Any]) -> str:
    """Support `description` or fallback to legacy `goal` for reference comparison."""
    desc = idea.get("description")
    if isinstance(desc, str) and desc.strip():
        return desc.strip()
    goal = idea.get("goal")
    if isinstance(goal, str) and goal.strip():
        return goal.strip()
    return ""


def _build_content_tokens(idea: dict[str, Any]) -> set[str]:
    """
    Build content tokens from title, setting, core mechanics, and description/goal.
    Genre is intentionally excluded so two distinct games in the same genre are
    not penalized as duplicates simply for sharing a genre label.
    """
    parts = [
        str(idea.get("title") or ""),
        str(idea.get("setting") or ""),
        " ".join(_extract_mechanics_list(idea)),
        _extract_description_text(idea),
    ]
    return tokenize(" ".join(parts))


# ==============================================================================
# 4. DUPLICATE DETECTION
# ==============================================================================

def detect_duplicates(
    candidate: dict[str, Any],
    reference_ideas: list[dict[str, Any]],
    exclude_game_id: int | None = None,
) -> list[DuplicateMatch]:
    """
    Compare a candidate game idea against reference concepts using:
    - Normalized title equality / SequenceMatcher similarity (weight 0.45)
    - Content token Jaccard similarity across title, setting, mechanics, and
      description/goal (weight 0.55)

    Genre alone is NOT treated as a duplicate signal.
    When `exclude_game_id` is provided, any reference whose `id` matches is
    skipped to prevent self-matching.
    """
    candidate_title = candidate.get("title") if isinstance(candidate.get("title"), str) else ""
    norm_candidate_title = normalize_text(candidate_title)
    candidate_tokens = _build_content_tokens(candidate)

    if not norm_candidate_title and not candidate_tokens:
        return []

    matches: list[DuplicateMatch] = []

    for ref in reference_ideas:
        ref_id = ref.get("id")
        if exclude_game_id is not None and isinstance(ref_id, int) and ref_id == exclude_game_id:
            continue

        matched_id = ref_id if isinstance(ref_id, int) and not isinstance(ref_id, bool) else None
        ref_title = ref.get("title") if isinstance(ref.get("title"), str) else ""
        if not ref_title.strip():
            continue

        norm_ref_title = normalize_text(ref_title)
        ref_tokens = _build_content_tokens(ref)

        title_sim = sequence_similarity(candidate_title, ref_title)
        content_sim = jaccard_similarity(candidate_tokens, ref_tokens)
        weighted_sim = round(
            TITLE_SIMILARITY_WEIGHT * title_sim + CONTENT_JACCARD_WEIGHT * content_sim,
            3,
        )

        exact_title_match = bool(norm_candidate_title) and norm_candidate_title == norm_ref_title
        exact_content_match = bool(candidate_tokens) and content_sim >= 0.90

        id_label = f" (ID #{matched_id})" if matched_id is not None else ""

        if exact_title_match or exact_content_match or weighted_sim >= EXACT_DUPLICATE_THRESHOLD:
            match_type: Literal["exact", "near"] = "exact"
            if exact_title_match:
                reason = (
                    f"Normalized title matches existing concept '{ref_title}'{id_label} "
                    f"(title similarity: {title_sim:.2f}, content overlap: {content_sim:.2f})."
                )
            else:
                reason = (
                    f"Very high textual overlap with existing concept '{ref_title}'{id_label} "
                    f"(combined similarity: {weighted_sim:.2f}, title: {title_sim:.2f}, content: {content_sim:.2f})."
                )
            matches.append(
                DuplicateMatch(
                    matched_id=matched_id,
                    matched_title=ref_title,
                    matched_genre=ref.get("genre") if isinstance(ref.get("genre"), str) else None,
                    match_type=match_type,
                    similarity_score=1.0 if exact_title_match else weighted_sim,
                    title_similarity=round(title_sim, 3),
                    content_similarity=round(content_sim, 3),
                    reason=reason,
                )
            )
        elif weighted_sim >= NEAR_DUPLICATE_THRESHOLD:
            shared_terms = sorted(candidate_tokens & ref_tokens)[:6]
            terms_note = f" Shared terms: {', '.join(shared_terms)}." if shared_terms else ""
            matches.append(
                DuplicateMatch(
                    matched_id=matched_id,
                    matched_title=ref_title,
                    matched_genre=ref.get("genre") if isinstance(ref.get("genre"), str) else None,
                    match_type="near",
                    similarity_score=weighted_sim,
                    title_similarity=round(title_sim, 3),
                    content_similarity=round(content_sim, 3),
                    reason=(
                        f"Near-duplicate of existing concept '{ref_title}'{id_label} "
                        f"(combined similarity: {weighted_sim:.2f}, title: {title_sim:.2f}, "
                        f"content: {content_sim:.2f}).{terms_note}"
                    ),
                )
            )

    matches.sort(key=lambda item: item.similarity_score, reverse=True)
    return matches


# ==============================================================================
# 5. INDIVIDUAL EVALUATION CHECKS
# ==============================================================================

def _is_non_empty_field(idea: dict[str, Any], field: str) -> bool:
    if field not in idea or idea[field] is None:
        return False
    value = idea[field]
    if field == "core_mechanics":
        return isinstance(value, list) and any(
            isinstance(item, str) and item.strip() for item in value
        )
    if field == "max_players":
        return not isinstance(value, bool) and isinstance(value, int)
    if isinstance(value, str):
        return bool(value.strip())
    return False


def _check_required_fields(idea: dict[str, Any]) -> CheckResult:
    max_score = SCORING_WEIGHTS["required_fields"]
    missing = [field for field in REQUIRED_FIELDS if not _is_non_empty_field(idea, field)]
    if not missing:
        return CheckResult(
            check_id="required_fields",
            name="Required Fields & Schema",
            status="pass",
            score=max_score,
            max_score=max_score,
            message="All required fields are present and non-empty.",
        )

    present_count = len(REQUIRED_FIELDS) - len(missing)
    partial = round(max_score * (present_count / len(REQUIRED_FIELDS)))
    return CheckResult(
        check_id="required_fields",
        name="Required Fields & Schema",
        status="fail",
        score=partial,
        max_score=max_score,
        message=f"Missing or empty required field(s): {', '.join(missing)}.",
        suggestion=f"Provide valid values for: {', '.join(missing)}.",
    )


def _check_title_quality(idea: dict[str, Any]) -> CheckResult:
    max_score = SCORING_WEIGHTS["title_quality"]
    raw_title = idea.get("title")
    if not isinstance(raw_title, str) or not raw_title.strip():
        return CheckResult(
            check_id="title_quality",
            name="Title Quality",
            status="fail",
            score=0,
            max_score=max_score,
            message="Title is missing or empty.",
            suggestion="Add a concise, memorable title (3–100 characters).",
        )

    title = raw_title.strip()
    norm = normalize_text(title)
    if norm in PLACEHOLDER_TITLES:
        return CheckResult(
            check_id="title_quality",
            name="Title Quality",
            status="fail",
            score=2,
            max_score=max_score,
            message=f"Title '{title}' looks like a generic placeholder.",
            suggestion="Replace the placeholder with a distinctive game title.",
        )

    if len(title) < 3 or len(title) > 100:
        return CheckResult(
            check_id="title_quality",
            name="Title Quality",
            status="warn",
            score=5,
            max_score=max_score,
            message=f"Title length ({len(title)} chars) is outside the recommended 3–100 character range.",
            suggestion="Keep the title concise and readable (between 3 and 100 characters).",
        )

    return CheckResult(
        check_id="title_quality",
        name="Title Quality",
        status="pass",
        score=max_score,
        max_score=max_score,
        message=f"Title '{title}' meets length and non-placeholder constraints.",
    )


def _check_description_quality(idea: dict[str, Any]) -> CheckResult:
    max_score = SCORING_WEIGHTS["description_quality"]
    raw_desc = idea.get("description")
    if not isinstance(raw_desc, str) or not raw_desc.strip():
        return CheckResult(
            check_id="description_quality",
            name="Description Quality",
            status="fail",
            score=0,
            max_score=max_score,
            message="Description is missing or empty.",
            suggestion="Write a concrete 1–3 sentence description covering the premise, conflict, and player goal.",
        )

    desc = raw_desc.strip()
    norm = normalize_text(desc)
    words = norm.split()
    has_vague_phrase = any(phrase in norm for phrase in VAGUE_PHRASES)

    if len(desc) < 20 or len(words) < 4:
        return CheckResult(
            check_id="description_quality",
            name="Description Quality",
            status="fail",
            score=3,
            max_score=max_score,
            message=f"Description is too short ({len(desc)} chars, {len(words)} words).",
            suggestion="Expand the description to at least 40 characters and 7 words explaining what players do.",
        )

    if len(desc) < 40 or len(words) < 7 or has_vague_phrase:
        reason_parts = []
        if len(desc) < 40 or len(words) < 7:
            reason_parts.append(f"short ({len(desc)} chars, {len(words)} words)")
        if has_vague_phrase:
            reason_parts.append("contains vague filler phrasing")
        return CheckResult(
            check_id="description_quality",
            name="Description Quality",
            status="warn",
            score=8,
            max_score=max_score,
            message=f"Description needs more specificity: {', '.join(reason_parts)}.",
            suggestion="Replace generic phrases with concrete gameplay objectives, stakes, and setting details.",
        )

    return CheckResult(
        check_id="description_quality",
        name="Description Quality",
        status="pass",
        score=max_score,
        max_score=max_score,
        message=f"Description is substantive ({len(desc)} chars, {len(words)} words).",
    )


def _check_genre_consistency(idea: dict[str, Any]) -> CheckResult:
    max_score = SCORING_WEIGHTS["genre_consistency"]
    raw_genre = idea.get("genre")
    if not isinstance(raw_genre, str) or not raw_genre.strip():
        return CheckResult(
            check_id="genre_consistency",
            name="Genre Consistency",
            status="fail",
            score=0,
            max_score=max_score,
            message="Genre is missing or empty.",
            suggestion=f"Specify one of the supported genres: {', '.join(available_genres)}.",
        )

    genre_norm = raw_genre.strip().lower()
    supported_norm = {g.lower() for g in available_genres}
    if genre_norm in supported_norm:
        return CheckResult(
            check_id="genre_consistency",
            name="Genre Consistency",
            status="pass",
            score=max_score,
            max_score=max_score,
            message=f"Genre '{raw_genre.strip()}' matches PlayForge supported genres.",
        )

    return CheckResult(
        check_id="genre_consistency",
        name="Genre Consistency",
        status="warn",
        score=5,
        max_score=max_score,
        message=f"Genre '{raw_genre.strip()}' is not in the core supported genre list ({', '.join(available_genres)}).",
        suggestion=f"Align the genre with PlayForge's supported genres or explicitly extend the catalog: {', '.join(available_genres)}.",
    )


def _check_difficulty_validity(idea: dict[str, Any]) -> CheckResult:
    max_score = SCORING_WEIGHTS["difficulty_validity"]
    raw_diff = idea.get("difficulty")
    if isinstance(raw_diff, str) and raw_diff.strip() in ALLOWED_DIFFICULTIES:
        return CheckResult(
            check_id="difficulty_validity",
            name="Difficulty Validity",
            status="pass",
            score=max_score,
            max_score=max_score,
            message=f"Difficulty '{raw_diff.strip()}' is valid.",
        )

    return CheckResult(
        check_id="difficulty_validity",
        name="Difficulty Validity",
        status="fail",
        score=0,
        max_score=max_score,
        message=f"Invalid difficulty '{raw_diff}'. Expected one of: {', '.join(ALLOWED_DIFFICULTIES)}.",
        suggestion=f"Set difficulty to one of: {', '.join(ALLOWED_DIFFICULTIES)}.",
    )


def _check_player_count_validity(idea: dict[str, Any]) -> CheckResult:
    max_score = SCORING_WEIGHTS["player_count_validity"]
    raw_players = idea.get("max_players")
    if isinstance(raw_players, bool) or not isinstance(raw_players, int):
        return CheckResult(
            check_id="player_count_validity",
            name="Player Count Validity",
            status="fail",
            score=0,
            max_score=max_score,
            message=f"max_players must be an integer, got {type(raw_players).__name__}.",
            suggestion=f"Set max_players to a whole number between {min_supported_players} and {max_supported_players}.",
        )

    if min_supported_players <= raw_players <= max_supported_players:
        return CheckResult(
            check_id="player_count_validity",
            name="Player Count Validity",
            status="pass",
            score=max_score,
            max_score=max_score,
            message=f"max_players ({raw_players}) is within {min_supported_players}–{max_supported_players}.",
        )

    return CheckResult(
        check_id="player_count_validity",
        name="Player Count Validity",
        status="fail",
        score=0,
        max_score=max_score,
        message=f"max_players ({raw_players}) is outside the supported range ({min_supported_players}–{max_supported_players}).",
        suggestion=f"Choose a player count between {min_supported_players} and {max_supported_players}.",
    )


def _check_setting_completeness(idea: dict[str, Any]) -> CheckResult:
    max_score = SCORING_WEIGHTS["setting_completeness"]
    raw_setting = idea.get("setting")
    if not isinstance(raw_setting, str) or not raw_setting.strip():
        return CheckResult(
            check_id="setting_completeness",
            name="Setting Completeness",
            status="fail",
            score=0,
            max_score=max_score,
            message="Setting is missing or empty.",
            suggestion="Describe where and when the game takes place (at least 15 characters and 3 words).",
        )

    setting = raw_setting.strip()
    words = normalize_text(setting).split()
    if len(setting) < 15 or len(words) < 3:
        return CheckResult(
            check_id="setting_completeness",
            name="Setting Completeness",
            status="warn",
            score=5,
            max_score=max_score,
            message=f"Setting '{setting}' is brief ({len(setting)} chars, {len(words)} words).",
            suggestion="Add environmental details (era, atmosphere, or key location features).",
        )

    return CheckResult(
        check_id="setting_completeness",
        name="Setting Completeness",
        status="pass",
        score=max_score,
        max_score=max_score,
        message="Setting is clearly described.",
    )


def _check_core_mechanics(idea: dict[str, Any]) -> CheckResult:
    max_score = SCORING_WEIGHTS["core_mechanics_completeness"]
    mechanics = _extract_mechanics_list(idea)
    if not mechanics:
        return CheckResult(
            check_id="core_mechanics_completeness",
            name="Core Mechanics Completeness",
            status="fail",
            score=0,
            max_score=max_score,
            message="No core mechanics provided.",
            suggestion="Provide at least 2 distinct core gameplay mechanics (e.g., 'stealth infiltration', 'resource crafting').",
        )

    normalized_unique = {normalize_text(m) for m in mechanics if len(m.strip()) >= 3}
    if len(normalized_unique) < len(mechanics):
        return CheckResult(
            check_id="core_mechanics_completeness",
            name="Core Mechanics Completeness",
            status="warn",
            score=6,
            max_score=max_score,
            message="Core mechanics contain duplicate or overly short entries.",
            suggestion="Deduplicate mechanics and describe each with at least 3 characters.",
        )

    if len(normalized_unique) == 1:
        return CheckResult(
            check_id="core_mechanics_completeness",
            name="Core Mechanics Completeness",
            status="warn",
            score=7,
            max_score=max_score,
            message="Only 1 core mechanic provided.",
            suggestion="Add 1–3 complementary mechanics to deepen the gameplay loop.",
        )

    return CheckResult(
        check_id="core_mechanics_completeness",
        name="Core Mechanics Completeness",
        status="pass",
        score=max_score,
        max_score=max_score,
        message=f"Provided {len(normalized_unique)} distinct core mechanics.",
    )


def _check_target_audience(idea: dict[str, Any]) -> CheckResult:
    max_score = SCORING_WEIGHTS["target_audience_clarity"]
    raw_audience = idea.get("target_audience")
    if not isinstance(raw_audience, str) or not raw_audience.strip():
        return CheckResult(
            check_id="target_audience_clarity",
            name="Target Audience Clarity",
            status="fail",
            score=0,
            max_score=max_score,
            message="Target audience is missing or empty.",
            suggestion="Specify who the game is for (e.g., 'Co-op strategy players aged 13+').",
        )

    audience = raw_audience.strip()
    norm = normalize_text(audience)
    if norm in GENERIC_AUDIENCES or len(audience) < 10 or len(norm.split()) < 2:
        return CheckResult(
            check_id="target_audience_clarity",
            name="Target Audience Clarity",
            status="warn",
            score=2,
            max_score=max_score,
            message=f"Target audience '{audience}' is overly broad or vague.",
            suggestion="Clarify player preferences, skill level, or age range.",
        )

    return CheckResult(
        check_id="target_audience_clarity",
        name="Target Audience Clarity",
        status="pass",
        score=max_score,
        max_score=max_score,
        message="Target audience is specific and clear.",
    )


def _check_originality(duplicate_matches: list[DuplicateMatch]) -> CheckResult:
    max_score = SCORING_WEIGHTS["originality_duplicate_check"]
    if not duplicate_matches:
        return CheckResult(
            check_id="originality_duplicate_check",
            name="Originality / Duplicate Check",
            status="pass",
            score=max_score,
            max_score=max_score,
            message="No exact or near-duplicate concepts found against reference ideas.",
        )

    top_match = duplicate_matches[0]
    if top_match.match_type == "exact":
        return CheckResult(
            check_id="originality_duplicate_check",
            name="Originality / Duplicate Check",
            status="fail",
            score=0,
            max_score=max_score,
            message=top_match.reason,
            suggestion=f"Change the title, setting, or core mechanics to differentiate from '{top_match.matched_title}'.",
        )

    return CheckResult(
        check_id="originality_duplicate_check",
        name="Originality / Duplicate Check",
        status="warn",
        score=2,
        max_score=max_score,
        message=top_match.reason,
        suggestion=f"Revise the setting or mechanics to distinguish this concept from '{top_match.matched_title}'.",
    )


# ==============================================================================
# 6. MAIN EVALUATOR ENTRY POINT
# ==============================================================================

def evaluate_game_idea(
    idea: dict[str, Any],
    reference_ideas: list[dict[str, Any]] | None = None,
    exclude_game_id: int | None = None,
) -> EvaluationReport:
    """
    Run all deterministic evaluation checks against a game idea dictionary and
    return an explainable EvaluationReport (0–100 score).
    """
    if not isinstance(idea, dict):
        raise ValueError("Game idea payload must be a JSON object (dictionary).")

    references = reference_ideas if reference_ideas is not None else []
    duplicate_matches = detect_duplicates(
        idea,
        references,
        exclude_game_id=exclude_game_id,
    )

    checks = [
        _check_required_fields(idea),
        _check_title_quality(idea),
        _check_description_quality(idea),
        _check_genre_consistency(idea),
        _check_difficulty_validity(idea),
        _check_player_count_validity(idea),
        _check_setting_completeness(idea),
        _check_core_mechanics(idea),
        _check_target_audience(idea),
        _check_originality(duplicate_matches),
    ]

    overall_score = sum(check.score for check in checks)
    passed_checks = [check.check_id for check in checks if check.status == "pass"]
    failed_checks = [check.check_id for check in checks if check.status == "fail"]
    warnings = [check.message for check in checks if check.status == "warn"]
    suggestions = [check.suggestion for check in checks if check.suggestion]

    has_critical_failure = any(
        check.status == "fail" and check.check_id in CRITICAL_CHECK_IDS
        for check in checks
    )

    if overall_score < FAIL_SCORE_THRESHOLD or has_critical_failure:
        eval_status: EvaluationStatus = "fail"
    elif overall_score >= PASS_SCORE_THRESHOLD and not failed_checks and not warnings:
        eval_status = "pass"
    else:
        eval_status = "needs_improvement"

    return EvaluationReport(
        overall_score=overall_score,
        max_score=100,
        status=eval_status,
        checks=checks,
        passed_checks=passed_checks,
        failed_checks=failed_checks,
        warnings=warnings,
        suggestions=suggestions,
        duplicate_matches=duplicate_matches,
    )
