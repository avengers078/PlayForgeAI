import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";

function jsonResponse(body: unknown, status = 200): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const HEALTH = {
  status: "ok",
  app_name: "PlayForge AI",
  tagline: "Intelligent Game Content Engine",
  version: "0.9.0",
  environment: "development",
  ai_provider_configured: false,
  supported_genres: ["Sci-Fi", "Fantasy"],
};

const EXP = {
  id: 1,
  name: "Prompt Comparison",
  description: null,
  objective: "Compare baseline vs refined prompt",
  status: "Running",
  created_at: "2026-12-29T12:00:00Z",
  updated_at: "2026-12-29T12:00:00Z",
  variants: [
    {
      id: 10,
      experiment_id: 1,
      name: "Sample Baseline",
      provider: "sample",
      temperature: 0.7,
      model: null,
      prompt_template: null,
      config_snapshot: { name: "Sample Baseline", provider: "sample", temperature: 0.7 },
      created_at: "2026-12-29T12:01:00Z",
    },
  ],
};

const IDEA = {
  id: 5,
  title: "Starbound Chronicles",
  description: "Restore power to the colony ship.",
  genre: "Sci-Fi",
  difficulty: "Normal",
  max_players: 2,
  setting: "An abandoned orbital station",
  core_mechanics: ["Time-loop puzzle solving"],
  target_audience: null,
  provider: "sample",
  ai_model: null,
  token_usage: null,
  experiment_id: 1,
  variant_id: 10,
  config_snapshot: { name: "Sample Baseline" },
  created_at: "2026-12-29T12:02:00Z",
};

beforeEach(() => {
  window.history.pushState({}, "", "/");
  vi.stubGlobal("fetch", vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("Experiment Lab Frontend", () => {
  it("navigates to /experiments, displays empty state, and creates experiment", async () => {
    const user = userEvent.setup();
    let created = false;

    vi.mocked(fetch).mockImplementation((input, init) => {
      const url = typeof input === "string" ? input : input.toString();
      if (url.endsWith("/health")) return Promise.resolve(jsonResponse(HEALTH));
      if (url.endsWith("/games/history/stats")) {
        return Promise.resolve(
          jsonResponse({
            total_ideas: 0,
            sample_count: 0,
            gemini_count: 0,
            evaluation_count: 0,
            average_evaluation_score: null,
            status_counts: { pass: 0, needs_improvement: 0, fail: 0 },
          })
        );
      }
      if (url.includes("/games/history?")) {
        return Promise.resolve(jsonResponse({ total: 0, limit: 5, offset: 0, items: [] }));
      }
      if (url.endsWith("/experiments") && init?.method === "POST") {
        created = true;
        return Promise.resolve(jsonResponse(EXP, 201));
      }
      if (url.endsWith("/experiments")) {
        return Promise.resolve(jsonResponse(created ? [EXP] : []));
      }
      if (url.endsWith("/experiments/1")) {
        return Promise.resolve(jsonResponse({ ...EXP, generated_ideas: [IDEA] }));
      }
      if (url.endsWith("/experiments/1/comparison")) {
        return Promise.resolve(
          jsonResponse({
            experiment_id: 1,
            experiment_name: EXP.name,
            status: "Running",
            small_sample_threshold: 10,
            small_sample_warning: true,
            methodology_note: "Descriptive only.",
            variants: [
              {
                variant_id: 10,
                variant_name: "Sample Baseline",
                provider: "sample",
                model: null,
                temperature: 0.7,
                prompt_template: null,
                config_snapshot: {},
                generated_count: 1,
                evaluation_count: 1,
                average_evaluation_score: 90,
                evaluation_status_counts: { pass: 0, needs_improvement: 0, fail: 1 },
                feedback_count: 0,
                average_rating: null,
                would_play_count: 0,
                would_play_rate: null,
                small_sample: true,
              },
            ],
          })
        );
      }
      if (url.endsWith("/experiments/1/feedback")) {
        return Promise.resolve(jsonResponse([]));
      }
      if (url.endsWith("/games/5/feedback") && init?.method === "POST") {
        return Promise.resolve(
          jsonResponse(
            {
              id: 1,
              game_idea_id: 5,
              experiment_id: 1,
              variant_id: 10,
              rating: 4,
              would_play: true,
              comment: "Fun concept",
              tester_label: "Tester-1",
              is_real_feedback: true,
              created_at: "2026-12-29T12:10:00Z",
            },
            201
          )
        );
      }
      return Promise.resolve(jsonResponse({ detail: "Not found" }, 404));
    });

    render(<App />);
    await user.click(screen.getByRole("link", { name: "Experiment Lab" }));
    expect(window.location.pathname).toBe("/experiments");

    expect(await screen.findByText(/No experiments yet/i)).toBeInTheDocument();

    await user.type(screen.getByLabelText("Experiment Name"), "Prompt Comparison");
    await user.click(screen.getByRole("button", { name: "Create Experiment" }));

    await waitFor(() => {
      expect(screen.getByText(/Small sample notice/i)).toBeInTheDocument();
    });
    expect(screen.getByText("No feedback")).toBeInTheDocument();
    expect(screen.getByText("90.0 (n=1)")).toBeInTheDocument();

    await user.type(screen.getByLabelText(/Tester Label/i), "Tester-1");
    await user.type(screen.getByLabelText(/Written Feedback/i), "Fun concept");
    await user.click(screen.getByRole("button", { name: "Submit Feedback" }));

    expect(await screen.findByText("Player feedback recorded.")).toBeInTheDocument();
  });
});
