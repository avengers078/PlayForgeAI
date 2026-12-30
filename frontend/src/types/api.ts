export type DifficultyLevel = "Easy" | "Normal" | "Hard";
export type ProviderType = "sample" | "gemini";
export type EvaluationStatus = "pass" | "needs_improvement" | "fail";
export type CheckStatus = "pass" | "warn" | "fail";

export interface HealthResponse {
  status: string;
  app_name: string;
  tagline: string;
  version: string;
  environment: string;
  ai_provider_configured: boolean;
  supported_genres: string[];
}

export interface TokenUsage {
  prompt_tokens: number | null;
  output_tokens: number | null;
  total_tokens: number | null;
}

export interface GameIdeaResponse {
  id: number | null;
  source: ProviderType;
  title: string;
  description: string | null;
  genre: string;
  mode: string;
  max_players: number;
  difficulty: DifficultyLevel;
  tone: string | null;
  setting: string;
  core_mechanic: string;
  core_mechanics: string[];
  goal: string | null;
  target_audience: string | null;
  ai_model: string | null;
  token_usage: TokenUsage | null;
  created_at: string | null;
}

export interface GenerateGameRequest {
  genre: string;
  difficulty: DifficultyLevel;
  max_players: number;
  theme?: string | null;
  provider: ProviderType;
}

export interface EvaluateGameRequest {
  game_id?: number | null;
  title?: string | null;
  description?: string | null;
  genre?: string | null;
  difficulty?: string | null;
  max_players?: number | null;
  setting?: string | null;
  core_mechanics?: string[] | null;
  target_audience?: string | null;
  check_duplicates?: boolean;
}

export interface CheckResult {
  check_id: string;
  name: string;
  status: CheckStatus;
  score: number;
  max_score: number;
  message: string;
  suggestion: string | null;
}

export interface DuplicateMatch {
  matched_id: number | null;
  matched_title: string;
  matched_genre: string | null;
  match_type: "exact" | "near";
  similarity_score: number;
  title_similarity: number;
  content_similarity: number;
  reason: string;
}

export interface EvaluationReport {
  evaluation_id: number | null;
  game_idea_id: number | null;
  overall_score: number;
  max_score: number;
  status: EvaluationStatus;
  checks: CheckResult[];
  passed_checks: string[];
  failed_checks: string[];
  warnings: string[];
  suggestions: string[];
  duplicate_matches: DuplicateMatch[];
  limitations: string[];
}

export interface StoredEvaluationSummary {
  id: number;
  game_idea_id: number | null;
  overall_score: number;
  max_score: number;
  status: EvaluationStatus;
  checks: CheckResult[];
  passed_checks: string[];
  failed_checks: string[];
  warnings: string[];
  suggestions: string[];
  duplicate_matches: DuplicateMatch[];
  created_at: string;
}

export interface GameHistoryListResponse {
  total: number;
  limit: number;
  offset: number;
  items: GameIdeaResponse[];
}

export interface GameHistoryDetailResponse {
  game: GameIdeaResponse;
  evaluations: StoredEvaluationSummary[];
}

export interface HistoryStatsResponse {
  total_ideas: number;
  sample_count: number;
  gemini_count: number;
  evaluation_count: number;
  average_evaluation_score: number | null;
  status_counts: {
    pass: number;
    needs_improvement: number;
    fail: number;
    [key: string]: number;
  };
}

export type ExperimentStatus = "Draft" | "Running" | "Completed" | "Archived";

export interface VariantResponse {
  id: number;
  experiment_id: number;
  name: string;
  provider: ProviderType;
  temperature: number;
  model: string | null;
  prompt_template: string | null;
  config_snapshot: Record<string, unknown>;
  created_at: string;
}

export interface ExperimentResponse {
  id: number;
  name: string;
  description: string | null;
  objective: string | null;
  status: ExperimentStatus;
  created_at: string;
  updated_at: string;
  variants: VariantResponse[];
}

export interface ExperimentIdeaItem {
  id: number;
  title: string;
  description: string | null;
  genre: string;
  difficulty: string;
  max_players: number;
  setting: string;
  core_mechanics: string[];
  target_audience: string | null;
  provider: ProviderType;
  ai_model: string | null;
  token_usage: TokenUsage | null;
  experiment_id: number | null;
  variant_id: number | null;
  config_snapshot: Record<string, unknown> | null;
  created_at: string;
}

export interface ExperimentDetailResponse extends ExperimentResponse {
  generated_ideas: ExperimentIdeaItem[];
}

export interface VariantGenerationResponse {
  game: ExperimentIdeaItem;
  evaluation: EvaluationReport;
}

export interface VariantComparisonItem {
  variant_id: number;
  variant_name: string;
  provider: string;
  model: string | null;
  temperature: number;
  prompt_template: string | null;
  config_snapshot: Record<string, unknown>;
  generated_count: number;
  evaluation_count: number;
  average_evaluation_score: number | null;
  evaluation_status_counts: {
    pass: number;
    needs_improvement: number;
    fail: number;
    [key: string]: number;
  };
  feedback_count: number;
  average_rating: number | null;
  would_play_count: number;
  would_play_rate: number | null;
  small_sample: boolean;
}

export interface ExperimentComparisonResponse {
  experiment_id: number;
  experiment_name: string;
  status: string;
  small_sample_threshold: number;
  small_sample_warning: boolean;
  methodology_note: string;
  variants: VariantComparisonItem[];
}

export interface FeedbackResponse {
  id: number;
  game_idea_id: number;
  experiment_id: number | null;
  variant_id: number | null;
  rating: number;
  would_play: boolean;
  comment: string | null;
  tester_label: string | null;
  is_real_feedback: boolean;
  created_at: string;
}
