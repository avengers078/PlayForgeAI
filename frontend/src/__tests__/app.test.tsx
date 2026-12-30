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

const HEALTH_FIXTURE = {
  status: "ok",
  app_name: "PlayForge AI",
  tagline: "Intelligent Game Content Engine",
  version: "0.7.0",
  environment: "development",
  ai_provider_configured: false,
  supported_genres: ["Sci-Fi", "Fantasy", "Mystery", "Cyberpunk", "Survival"],
};

const STATS_FIXTURE = {
  total_ideas: 4,
  sample_count: 2,
  gemini_count: 2,
  evaluation_count: 3,
  average_evaluation_score: 82.5,
  status_counts: { pass: 2, needs_improvement: 1, fail: 0 },
};

const SAMPLE_IDEA = {
  id: 1,
  source: "sample",
  title: "Starbound Chronicles",
  description: "Restore power to the colony ship before oxygen runs out.",
  genre: "Sci-Fi",
  mode: "Single-Player",
  max_players: 1,
  difficulty: "Normal",
  tone: "Tense and wondrous",
  setting: "An abandoned orbital space station",
  core_mechanic: "time-loop puzzle solving",
  core_mechanics: ["time-loop puzzle solving"],
  goal: "Restore power to the colony ship before oxygen runs out.",
  target_audience: null,
  ai_model: null,
  token_usage: null,
  created_at: "2026-12-29T12:00:00Z",
};

const GEMINI_IDEA = {
  id: 2,
  source: "gemini",
  title: "Orbit Drift",
  description: "Navigate a failing solar relay and rescue stranded crew members.",
  genre: "Sci-Fi",
  mode: "Multiplayer (Up to 4 players)",
  max_players: 4,
  difficulty: "Hard",
  tone: null,
  setting: "A fractured orbital ring orbiting a dying red dwarf star",
  core_mechanic: "Zero-G grappling",
  core_mechanics: ["Zero-G grappling", "Co-op power routing"],
  goal: null,
  target_audience: "Strategy and co-op action players aged 13+",
  ai_model: "gemini-2.5-flash",
  token_usage: { prompt_tokens: 90, output_tokens: 150, total_tokens: 240 },
  created_at: "2026-12-29T13:00:00Z",
};

const EVAL_REPORT = {
  evaluation_id: 10,
  game_idea_id: 2,
  overall_score: 88,
  max_score: 100,
  status: "needs_improvement",
  checks: [
    {
      check_id: "required_fields",
      name: "Required Fields & Schema",
      status: "pass",
      score: 20,
      max_score: 20,
      message: "All required fields are present and non-empty.",
      suggestion: null,
    },
    {
      check_id: "originality_duplicate_check",
      name: "Originality / Duplicate Check",
      status: "warn",
      score: 2,
      max_score: 5,
      message: "Near-duplicate of existing concept 'Orbit Run' (ID #1).",
      suggestion: "Differentiate setting or core mechanics.",
    },
  ],
  passed_checks: ["required_fields"],
  failed_checks: [],
  warnings: ["Near-duplicate of existing concept 'Orbit Run' (ID #1)."],
  suggestions: ["Differentiate setting or core mechanics."],
  duplicate_matches: [
    {
      matched_id: 1,
      matched_title: "Orbit Run",
      matched_genre: "Sci-Fi",
      match_type: "near",
      similarity_score: 0.62,
      title_similarity: 0.72,
      content_similarity: 0.54,
      reason: "Near-duplicate of existing concept 'Orbit Run' (ID #1).",
    },
  ],
  limitations: ["Deterministic checks cannot judge subjective fun."],
};

beforeEach(() => {
  window.history.pushState({}, "", "/");
  vi.stubGlobal("fetch", vi.fn());
});

afterEach(() => {
  vi.unstubAllGlobals();
});

function mockFetch(handler: (url: string, init?: RequestInit) => Response | Promise<Response>) {
  vi.mocked(fetch).mockImplementation((input, init) => {
    const url = typeof input === "string" ? input : input.toString();
    return Promise.resolve(handler(url, init));
  });
}

describe("PlayForge AI Frontend", () => {
  it("renders real dashboard statistics from API", async () => {
    mockFetch((url) => {
      if (url.endsWith("/health")) return jsonResponse(HEALTH_FIXTURE);
      if (url.endsWith("/games/history/stats")) return jsonResponse(STATS_FIXTURE);
      if (url.includes("/games/history?")) {
        return jsonResponse({ total: 2, limit: 5, offset: 0, items: [GEMINI_IDEA, SAMPLE_IDEA] });
      }
      return jsonResponse({ detail: "Not found" }, 404);
    });

    render(<App />);

    expect(await screen.findByTestId("stat-total-ideas")).toHaveTextContent("4");
    expect(screen.getByTestId("stat-gemini-count")).toHaveTextContent("2");
    expect(screen.getByTestId("stat-sample-count")).toHaveTextContent("2");
    expect(screen.getByTestId("stat-eval-count")).toHaveTextContent("3");
    expect(screen.getByTestId("stat-avg-score")).toHaveTextContent("82.5");
    expect(screen.getByText("Orbit Drift")).toBeInTheDocument();
  });

  it("shows empty state when database has no records", async () => {
    mockFetch((url) => {
      if (url.endsWith("/health")) return jsonResponse(HEALTH_FIXTURE);
      if (url.endsWith("/games/history/stats")) {
        return jsonResponse({
          total_ideas: 0,
          sample_count: 0,
          gemini_count: 0,
          evaluation_count: 0,
          average_evaluation_score: null,
          status_counts: { pass: 0, needs_improvement: 0, fail: 0 },
        });
      }
      return jsonResponse({ total: 0, limit: 5, offset: 0, items: [] });
    });

    render(<App />);

    expect(
      await screen.findByText(/No evaluations recorded yet/i)
    ).toBeInTheDocument();
    expect(
      screen.getByText(/No generated ideas stored yet/i)
    ).toBeInTheDocument();
    expect(screen.getByTestId("stat-avg-score")).toHaveTextContent("—");
  });

  it("validates generator max players input and handles successful Gemini generation", async () => {
    const user = userEvent.setup();
    mockFetch((url) => {
      if (url.endsWith("/health")) return jsonResponse(HEALTH_FIXTURE);
      if (url.endsWith("/games/history/stats")) return jsonResponse(STATS_FIXTURE);
      if (url.includes("/games/history?")) {
        return jsonResponse({ total: 0, limit: 5, offset: 0, items: [] });
      }
      if (url.endsWith("/games/generate")) return jsonResponse(GEMINI_IDEA, 201);
      return jsonResponse({ detail: "Not found" }, 404);
    });

    render(<App />);
    await user.click(screen.getByRole("link", { name: "AI Generator" }));
    expect(window.location.pathname).toBe("/generator");

    const playersInput = screen.getByLabelText("Maximum Players");
    await user.clear(playersInput);
    await user.type(playersInput, "99");
    await user.click(screen.getByRole("button", { name: "Generate Game Idea" }));

    expect(
      await screen.findByText("Maximum players must be a whole number between 1 and 16.")
    ).toBeInTheDocument();

    await user.clear(playersInput);
    await user.type(playersInput, "4");
    await user.selectOptions(screen.getByLabelText("Provider"), "gemini");
    await user.click(screen.getByRole("button", { name: "Generate Game Idea" }));

    expect(await screen.findByText("Orbit Drift")).toBeInTheDocument();
    expect(screen.getByText("gemini-2.5-flash")).toBeInTheDocument();
    expect(screen.getByText(/total 240/i)).toBeInTheDocument();
    expect(screen.getByText("ID #2")).toBeInTheDocument();
  });

  it("displays explicit error when Gemini fails (503) without falling back to sample", async () => {
    const user = userEvent.setup();
    mockFetch((url) => {
      if (url.endsWith("/health")) return jsonResponse(HEALTH_FIXTURE);
      if (url.endsWith("/games/history/stats")) return jsonResponse(STATS_FIXTURE);
      if (url.includes("/games/history?")) {
        return jsonResponse({ total: 0, limit: 5, offset: 0, items: [] });
      }
      if (url.endsWith("/games/generate")) {
        return jsonResponse({ detail: "GEMINI_API_KEY is not configured." }, 503);
      }
      return jsonResponse({ detail: "Not found" }, 404);
    });

    render(<App />);
    await user.click(screen.getByRole("link", { name: "AI Generator" }));
    await user.selectOptions(screen.getByLabelText("Provider"), "gemini");
    await user.click(screen.getByRole("button", { name: "Generate Game Idea" }));

    expect(
      await screen.findByText(/HTTP 503.*GEMINI_API_KEY is not configured/i)
    ).toBeInTheDocument();
    expect(screen.queryByText("Starbound Chronicles")).not.toBeInTheDocument();
  });

  it("renders evaluation report, duplicate match, limitations, and saved idea picker", async () => {
    const user = userEvent.setup();
    mockFetch((url) => {
      if (url.endsWith("/health")) return jsonResponse(HEALTH_FIXTURE);
      if (url.endsWith("/games/history/stats")) return jsonResponse(STATS_FIXTURE);
      if (url.includes("/games/history/2")) {
        return jsonResponse({
          game: GEMINI_IDEA,
          evaluations: [
            {
              id: 10,
              game_idea_id: 2,
              overall_score: 88,
              max_score: 100,
              status: "needs_improvement",
              checks: [],
              passed_checks: ["required_fields"],
              failed_checks: [],
              warnings: ["Near-duplicate"],
              suggestions: [],
              duplicate_matches: [],
              created_at: "2026-12-29T13:05:00Z",
            },
          ],
        });
      }
      if (url.includes("/games/history?")) {
        return jsonResponse({
          total: 2,
          limit: 100,
          offset: 0,
          items: [GEMINI_IDEA, SAMPLE_IDEA],
        });
      }
      if (url.endsWith("/games/evaluate")) return jsonResponse(EVAL_REPORT);
      return jsonResponse({ detail: "Not found" }, 404);
    });

    render(<App />);
    await user.click(screen.getByRole("link", { name: "Content Evaluation" }));
    expect(window.location.pathname).toBe("/evaluation");

    await waitFor(() => {
      expect(screen.getByRole("option", { name: /Orbit Drift/i })).toBeInTheDocument();
    });

    // Search & select saved idea
    await user.type(screen.getByLabelText("Load Saved Idea"), "Orbit");
    await user.selectOptions(screen.getByLabelText("Select Saved Concept"), "2");

    expect(screen.getByLabelText("Title")).toHaveValue("Orbit Drift");
    expect(await screen.findByText(/Saved Idea Evaluation History/i)).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Run Evaluation" }));

    expect(await screen.findByTestId("eval-score")).toHaveTextContent("88/100");
    expect(screen.getByText("Report #10")).toBeInTheDocument();
    expect(screen.getByText("Orbit Run (ID #1)")).toBeInTheDocument();
    expect(screen.getByText("Required Fields & Schema")).toBeInTheDocument();
    expect(
      screen.getByText("Deterministic checks cannot judge subjective fun.")
    ).toBeInTheDocument();
  });

  it("supports history filtering, pagination, and record detail view", async () => {
    const user = userEvent.setup();
    const seenUrls: string[] = [];

    mockFetch((url) => {
      seenUrls.push(url);
      if (url.endsWith("/health")) return jsonResponse(HEALTH_FIXTURE);
      if (url.endsWith("/games/history/stats")) return jsonResponse(STATS_FIXTURE);
      if (url.includes("/games/history/2")) {
        return jsonResponse({
          game: GEMINI_IDEA,
          evaluations: [
            {
              id: 10,
              game_idea_id: 2,
              overall_score: 88,
              max_score: 100,
              status: "needs_improvement",
              checks: [],
              passed_checks: ["required_fields"],
              failed_checks: [],
              warnings: ["Near-duplicate"],
              suggestions: [],
              duplicate_matches: [],
              created_at: "2026-12-29T13:05:00Z",
            },
          ],
        });
      }
      if (url.includes("/games/history?")) {
        return jsonResponse({
          total: 6,
          limit: 5,
          offset: url.includes("offset=5") ? 5 : 0,
          items: [GEMINI_IDEA],
        });
      }
      return jsonResponse({ detail: "Not found" }, 404);
    });

    render(<App />);
    await user.click(screen.getByRole("link", { name: "Generation History" }));
    expect(window.location.pathname).toBe("/history");

    expect(await screen.findByText("Orbit Drift")).toBeInTheDocument();

    await user.click(screen.getByText("Orbit Drift"));
    expect(await screen.findByText(/Report #10 · 88\/100/i)).toBeInTheDocument();

    await user.selectOptions(screen.getByLabelText("Filter by genre"), "Sci-Fi");
    await user.selectOptions(screen.getByLabelText("Filter by provider"), "gemini");

    await waitFor(() => {
      expect(
        seenUrls.some(
          (u) => u.includes("genre=Sci-Fi") && u.includes("provider=gemini")
        )
      ).toBe(true);
    });

    await user.click(screen.getByRole("button", { name: "Next" }));
    await waitFor(() => {
      expect(seenUrls.some((u) => u.includes("offset=5"))).toBe(true);
    });
  });

  it("renders a 404 not-found page for unknown routes", async () => {
    window.history.pushState({}, "", "/does-not-exist");
    mockFetch((url) => {
      if (url.endsWith("/health")) return jsonResponse(HEALTH_FIXTURE);
      return jsonResponse({ detail: "Not found" }, 404);
    });

    render(<App />);
    expect(await screen.findByText("Page Not Found")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Return to Overview" })).toHaveAttribute(
      "href",
      "/"
    );
  });
});
