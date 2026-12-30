import { type FormEvent, useState } from "react";
import {
  EmptyState,
  LoadingState,
  PageHeader,
  ProviderBadge,
} from "../components/ui";
import { ApiError, generateGame } from "../lib/api";
import type {
  DifficultyLevel,
  GameIdeaResponse,
  ProviderType,
} from "../types/api";

interface GeneratorViewProps {
  supportedGenres: string[];
  aiConfigured: boolean | null;
  onEvaluateIdea: (idea: GameIdeaResponse) => void;
}

const DIFFICULTIES: DifficultyLevel[] = ["Easy", "Normal", "Hard"];
const FALLBACK_GENRES = ["Sci-Fi", "Fantasy", "Mystery", "Cyberpunk", "Survival"];

export function GeneratorView({
  supportedGenres,
  aiConfigured,
  onEvaluateIdea,
}: GeneratorViewProps) {
  const genres = supportedGenres.length > 0 ? supportedGenres : FALLBACK_GENRES;

  const [genre, setGenre] = useState(genres[0]);
  const [difficulty, setDifficulty] = useState<DifficultyLevel>("Normal");
  const [maxPlayers, setMaxPlayers] = useState("1");
  const [settingHint, setSettingHint] = useState("");
  const [toneHint, setToneHint] = useState("");
  const [goalHint, setGoalHint] = useState("");
  const [theme, setTheme] = useState("");
  const [provider, setProvider] = useState<ProviderType>("sample");

  const [validationError, setValidationError] = useState<string | null>(null);
  const [apiError, setApiError] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [result, setResult] = useState<GameIdeaResponse | null>(null);

  const composedTheme = [
    theme.trim(),
    settingHint.trim() ? `Setting: ${settingHint.trim()}` : "",
    toneHint.trim() ? `Tone: ${toneHint.trim()}` : "",
    goalHint.trim() ? `Goal: ${goalHint.trim()}` : "",
  ]
    .filter(Boolean)
    .join(" | ");

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setValidationError(null);
    setApiError(null);

    const parsedPlayers = Number(maxPlayers);
    if (
      !Number.isInteger(parsedPlayers) ||
      parsedPlayers < 1 ||
      parsedPlayers > 16
    ) {
      setValidationError(
        "Maximum players must be a whole number between 1 and 16."
      );
      return;
    }

    if (composedTheme.length > 300) {
      setValidationError(
        "Combined creative direction (theme, setting, tone, goal) must be 300 characters or fewer."
      );
      return;
    }

    setGenerating(true);
    try {
      const idea = await generateGame({
        genre,
        difficulty,
        max_players: parsedPlayers,
        theme: composedTheme || null,
        provider,
      });
      setResult(idea);
    } catch (err) {
      setResult(null);
      if (err instanceof ApiError) {
        if (err.status === 503) {
          setApiError(`Gemini is not configured (HTTP 503): ${err.detail}`);
        } else if (err.status === 429) {
          setApiError(`Rate limit reached (HTTP 429): ${err.detail}`);
        } else if (err.status === 504) {
          setApiError(`Request timed out (HTTP 504): ${err.detail}`);
        } else {
          setApiError(err.detail);
        }
      } else {
        setApiError("Unexpected error while generating game idea.");
      }
    } finally {
      setGenerating(false);
    }
  };

  return (
    <div className="section-stack">
      <PageHeader
        eyebrow="Content Generation"
        title="AI Generator"
        description="Configure structured constraints and generate persisted game concepts via Sample or Gemini."
      />

      <div className="two-col">
        <form className="panel form-grid" onSubmit={handleSubmit} noValidate>
          <div className="panel-header" style={{ marginBottom: 2 }}>
            <h2 className="panel-title">Generation Parameters</h2>
            <span className="badge neutral">
              {provider === "gemini" ? "LLM Mode" : "Demo Mode"}
            </span>
          </div>

          <div className="form-row">
            <div className="field">
              <label className="label" htmlFor="gen-genre">
                Genre
              </label>
              <select
                id="gen-genre"
                className="select"
                value={genre}
                onChange={(e) => setGenre(e.target.value)}
              >
                {genres.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>

            <div className="field">
              <label className="label" htmlFor="gen-difficulty">
                Difficulty
              </label>
              <select
                id="gen-difficulty"
                className="select"
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value as DifficultyLevel)}
              >
                {DIFFICULTIES.map((level) => (
                  <option key={level} value={level}>
                    {level}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="form-row">
            <div className="field">
              <label className="label" htmlFor="gen-players">
                Maximum Players
              </label>
              <input
                id="gen-players"
                className="input"
                type="number"
                min={1}
                max={16}
                step={1}
                value={maxPlayers}
                onChange={(e) => setMaxPlayers(e.target.value)}
              />
              <span className="helper-text">Allowed range: 1 to 16</span>
            </div>

            <div className="field">
              <label className="label" htmlFor="gen-provider">
                Provider
              </label>
              <select
                id="gen-provider"
                className="select"
                value={provider}
                onChange={(e) => setProvider(e.target.value as ProviderType)}
              >
                <option value="sample">Sample (Local Demo)</option>
                <option value="gemini">Gemini (Google Gen AI)</option>
              </select>
            </div>
          </div>

          {provider === "gemini" && aiConfigured === false && (
            <div className="banner warning">
              Gemini API key is not configured on the backend. Requests using the
              Gemini provider return HTTP 503 without falling back to sample output.
            </div>
          )}

          <hr className="form-divider" />
          <div className="form-section-title">Creative Direction (Optional)</div>

          <div className="form-row">
            <div className="field">
              <label className="label" htmlFor="gen-setting">
                Setting
              </label>
              <input
                id="gen-setting"
                className="input"
                placeholder="e.g., Orbital station"
                value={settingHint}
                onChange={(e) => setSettingHint(e.target.value)}
              />
            </div>

            <div className="field">
              <label className="label" htmlFor="gen-tone">
                Tone
              </label>
              <input
                id="gen-tone"
                className="input"
                placeholder="e.g., Tense, hopeful"
                value={toneHint}
                onChange={(e) => setToneHint(e.target.value)}
              />
            </div>
          </div>

          <div className="field">
            <label className="label" htmlFor="gen-goal">
              Goal
            </label>
            <input
              id="gen-goal"
              className="input"
              placeholder="e.g., Restore beacon before the storm hits"
              value={goalHint}
              onChange={(e) => setGoalHint(e.target.value)}
            />
          </div>

          <div className="field">
            <label className="label" htmlFor="gen-theme">
              Theme or Creative Direction (Optional)
            </label>
            <textarea
              id="gen-theme"
              className="textarea"
              maxLength={300}
              placeholder="Additional hooks, constraints, or stylistic references."
              value={theme}
              onChange={(e) => setTheme(e.target.value)}
            />
            <span className="helper-text">
              {composedTheme.length}/300 combined characters sent as theme guidance
            </span>
          </div>

          {validationError && (
            <div className="field-error" role="alert">
              {validationError}
            </div>
          )}

          {apiError && (
            <div className="banner error" role="alert">
              {apiError}
            </div>
          )}

          <div className="btn-row">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={generating}
            >
              {generating ? "Generating..." : "Generate Game Idea"}
            </button>
          </div>
        </form>

        <div className="panel">
          <div className="panel-header">
            <h2 className="panel-title">Generated Concept</h2>
            {result && <ProviderBadge source={result.source} />}
          </div>

          {generating && (
            <LoadingState
              label={`Generating concept via ${
                provider === "gemini" ? "Gemini" : "sample provider"
              }...`}
            />
          )}

          {!generating && !result && (
            <EmptyState
              title="Ready to generate"
              description="Configure your parameters and generate a game idea to inspect its structured output."
            />
          )}

          {!generating && result && (
            <div>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                  gap: 12,
                }}
              >
                <h3 className="concept-title">{result.title}</h3>
                {result.id !== null && (
                  <span className="badge neutral mono">ID #{result.id}</span>
                )}
              </div>

              <p className="concept-body">{result.description || result.goal}</p>

              <div className="meta-grid">
                <div>
                  <div className="meta-label">Genre</div>
                  <div className="meta-value">{result.genre}</div>
                </div>
                <div>
                  <div className="meta-label">Difficulty</div>
                  <div className="meta-value">{result.difficulty}</div>
                </div>
                <div>
                  <div className="meta-label">Players</div>
                  <div className="meta-value">{result.mode}</div>
                </div>
              </div>

              {result.target_audience && (
                <div style={{ marginBottom: 12 }}>
                  <div className="meta-label">Target Audience</div>
                  <div style={{ marginTop: 4, color: "var(--ink)" }}>
                    {result.target_audience}
                  </div>
                </div>
              )}

              <div style={{ marginBottom: 12 }}>
                <div className="meta-label">Setting</div>
                <div style={{ marginTop: 4, color: "var(--ink)" }}>
                  {result.setting}
                </div>
              </div>

              {result.tone && (
                <div style={{ marginBottom: 12 }}>
                  <div className="meta-label">Tone</div>
                  <div style={{ marginTop: 4, color: "var(--ink-secondary)" }}>
                    {result.tone}
                  </div>
                </div>
              )}

              <div style={{ marginBottom: 14 }}>
                <div className="meta-label">Core Mechanics</div>
                <div className="chip-list">
                  {(result.core_mechanics.length > 0
                    ? result.core_mechanics
                    : [result.core_mechanic]
                  ).map((mech) => (
                    <span key={mech} className="chip">
                      {mech}
                    </span>
                  ))}
                </div>
              </div>

              {(result.ai_model || result.token_usage) && (
                <div className="banner info" style={{ marginBottom: 14 }}>
                  {result.ai_model && (
                    <div>
                      <strong>Model:</strong>{" "}
                      <span className="mono">{result.ai_model}</span>
                    </div>
                  )}
                  {result.token_usage && (
                    <div style={{ marginTop: 2 }}>
                      <strong>Tokens:</strong> prompt{" "}
                      {result.token_usage.prompt_tokens ?? "—"} · output{" "}
                      {result.token_usage.output_tokens ?? "—"} · total{" "}
                      {result.token_usage.total_tokens ?? "—"}
                    </div>
                  )}
                </div>
              )}

              <div className="btn-row">
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => onEvaluateIdea(result)}
                >
                  Evaluate This Idea
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
