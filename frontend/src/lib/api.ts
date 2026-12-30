import type {
  DifficultyLevel,
  EvaluateGameRequest,
  EvaluationReport,
  ExperimentComparisonResponse,
  ExperimentDetailResponse,
  ExperimentResponse,
  ExperimentStatus,
  FeedbackResponse,
  GameHistoryDetailResponse,
  GameHistoryListResponse,
  GameIdeaResponse,
  GenerateGameRequest,
  HealthResponse,
  HistoryStatsResponse,
  ProviderType,
  VariantGenerationResponse,
  VariantResponse,
} from "../types/api";

const DEFAULT_API_BASE_URL = "http://127.0.0.1:8000";

export const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || DEFAULT_API_BASE_URL
).replace(/\/+$/, "");

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const url = `${API_BASE_URL}${path}`;
  let response: Response;

  try {
    response = await fetch(url, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init?.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(
      0,
      "Cannot reach the PlayForge AI backend. Ensure the FastAPI server is running."
    );
  }

  if (!response.ok) {
    let detail = `Request failed with status ${response.status}.`;
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") {
        detail = body.detail;
      } else if (Array.isArray(body?.detail)) {
        detail = body.detail
          .map((item: { msg?: string; loc?: (string | number)[] }) => {
            const field = item.loc ? item.loc[item.loc.length - 1] : "field";
            return `${String(field)}: ${item.msg ?? "invalid value"}`;
          })
          .join("; ");
      }
    } catch {
      // Keep default status message when body is not JSON
    }
    throw new ApiError(response.status, detail);
  }

  return (await response.json()) as T;
}

export function fetchHealth(): Promise<HealthResponse> {
  return request<HealthResponse>("/health");
}

export function fetchHistoryStats(): Promise<HistoryStatsResponse> {
  return request<HistoryStatsResponse>("/games/history/stats");
}

export interface HistoryQueryParams {
  limit?: number;
  offset?: number;
  genre?: string;
  provider?: ProviderType | "";
}

export function fetchHistory(
  params: HistoryQueryParams = {}
): Promise<GameHistoryListResponse> {
  const query = new URLSearchParams();
  query.set("limit", String(params.limit ?? 10));
  query.set("offset", String(params.offset ?? 0));
  if (params.genre) {
    query.set("genre", params.genre);
  }
  if (params.provider) {
    query.set("provider", params.provider);
  }
  return request<GameHistoryListResponse>(`/games/history?${query.toString()}`);
}

export function fetchHistoryDetail(
  gameId: number
): Promise<GameHistoryDetailResponse> {
  return request<GameHistoryDetailResponse>(`/games/history/${gameId}`);
}

export function generateGame(
  payload: GenerateGameRequest
): Promise<GameIdeaResponse> {
  return request<GameIdeaResponse>("/games/generate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function evaluateGame(
  payload: EvaluateGameRequest
): Promise<EvaluationReport> {
  return request<EvaluationReport>("/games/evaluate", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function formatDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const parsed = new Date(iso);
  if (Number.isNaN(parsed.getTime())) return iso;
  return parsed.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

// ==============================================================================
// Experiment Lab & Player Feedback API (Module 10)
// ==============================================================================

export function fetchExperiments(status?: ExperimentStatus): Promise<ExperimentResponse[]> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : "";
  return request<ExperimentResponse[]>(`/experiments${qs}`);
}

export function createExperiment(payload: {
  name: string;
  description?: string | null;
  objective?: string | null;
  status?: ExperimentStatus;
}): Promise<ExperimentResponse> {
  return request<ExperimentResponse>("/experiments", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchExperimentDetail(experimentId: number): Promise<ExperimentDetailResponse> {
  return request<ExperimentDetailResponse>(`/experiments/${experimentId}`);
}

export function updateExperimentStatus(
  experimentId: number,
  status: ExperimentStatus
): Promise<ExperimentResponse> {
  return request<ExperimentResponse>(`/experiments/${experimentId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status }),
  });
}

export function addExperimentVariant(
  experimentId: number,
  payload: {
    name: string;
    provider: ProviderType;
    temperature: number;
    model?: string | null;
    prompt_template?: string | null;
  }
): Promise<VariantResponse> {
  return request<VariantResponse>(`/experiments/${experimentId}/variants`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function generateForVariant(
  experimentId: number,
  variantId: number,
  payload: {
    genre: string;
    difficulty: DifficultyLevel;
    max_players: number;
    theme?: string | null;
  }
): Promise<VariantGenerationResponse> {
  return request<VariantGenerationResponse>(
    `/experiments/${experimentId}/variants/${variantId}/generate`,
    {
      method: "POST",
      body: JSON.stringify(payload),
    }
  );
}

export function fetchExperimentComparison(
  experimentId: number
): Promise<ExperimentComparisonResponse> {
  return request<ExperimentComparisonResponse>(
    `/experiments/${experimentId}/comparison`
  );
}

export function fetchExperimentFeedback(
  experimentId: number
): Promise<FeedbackResponse[]> {
  return request<FeedbackResponse[]>(`/experiments/${experimentId}/feedback`);
}

export function submitPlayerFeedback(
  gameId: number,
  payload: {
    rating: number;
    would_play: boolean;
    comment?: string | null;
    tester_label?: string | null;
  }
): Promise<FeedbackResponse> {
  return request<FeedbackResponse>(`/games/${gameId}/feedback`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
