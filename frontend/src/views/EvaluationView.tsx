import { type FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import {
  EmptyState,
  LoadingState,
  PageHeader,
  StatusBadge,
} from "../components/ui";
import {
  ApiError,
  evaluateGame,
  fetchHistory,
  fetchHistoryDetail,
  formatDateTime,
} from "../lib/api";
import type {
  EvaluationReport,
  GameIdeaResponse,
  StoredEvaluationSummary,
} from "../types/api";

interface EvaluationViewProps {
  initialIdea: GameIdeaResponse | null;
  onClearInitial: () => void;
}

export function EvaluationView({
  initialIdea,
  onClearInitial,
}: EvaluationViewProps) {
  const [savedIdeas, setSavedIdeas] = useState<GameIdeaResponse[]>([]);
  const [savedLoading, setSavedLoading] = useState(false);
  const [pickerSearch, setPickerSearch] = useState("");
  const [selectedHistory, setSelectedHistory] = useState<StoredEvaluationSummary[]>([]);

  const [gameId, setGameId] = useState<string>("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [genre, setGenre] = useState("Sci-Fi");
  const [difficulty, setDifficulty] = useState("Normal");
  const [maxPlayers, setMaxPlayers] = useState("1");
  const [setting, setSetting] = useState("");
  const [mechanicsText, setMechanicsText] = useState("");
  const [targetAudience, setTargetAudience] = useState("");
  const [checkDuplicates, setCheckDuplicates] = useState(true);

  const [evaluating, setEvaluating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [report, setReport] = useState<EvaluationReport | null>(null);

  const populateFromIdea = useCallback((idea: GameIdeaResponse) => {
    setGameId(idea.id !== null ? String(idea.id) : "");
    setTitle(idea.title);
    setDescription(idea.description ?? idea.goal ?? "");
    setGenre(idea.genre);
    setDifficulty(idea.difficulty);
    setMaxPlayers(String(idea.max_players));
    setSetting(idea.setting);
    setMechanicsText(
      (idea.core_mechanics.length > 0
        ? idea.core_mechanics
        : [idea.core_mechanic]
      ).join(", ")
    );
    setTargetAudience(idea.target_audience ?? "");
    setReport(null);
    setError(null);
  }, []);

  const loadEvalHistory = useCallback(async (id: number) => {
    try {
      const detail = await fetchHistoryDetail(id);
      setSelectedHistory(detail.evaluations);
    } catch {
      setSelectedHistory([]);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    setSavedLoading(true);
    fetchHistory({ limit: 100, offset: 0 })
      .then((res) => {
        if (!cancelled) setSavedIdeas(res.items);
      })
      .catch(() => {
        if (!cancelled) setSavedIdeas([]);
      })
      .finally(() => {
        if (!cancelled) setSavedLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!initialIdea) return;
    populateFromIdea(initialIdea);
    if (initialIdea.id !== null) {
      void loadEvalHistory(initialIdea.id);
    }
    onClearInitial();
  }, [initialIdea, populateFromIdea, loadEvalHistory, onClearInitial]);

  const filteredIdeas = useMemo(() => {
    const q = pickerSearch.trim().toLowerCase();
    if (!q) return savedIdeas;
    return savedIdeas.filter(
      (item) =>
        item.title.toLowerCase().includes(q) ||
        item.genre.toLowerCase().includes(q) ||
        item.source.toLowerCase().includes(q)
    );
  }, [savedIdeas, pickerSearch]);

  const handleSelectSavedIdea = async (value: string) => {
    if (!value) {
      setGameId("");
      setSelectedHistory([]);
      return;
    }
    const idNum = Number(value);
    const chosen = savedIdeas.find((item) => item.id === idNum);
    if (chosen) {
      populateFromIdea(chosen);
      await loadEvalHistory(idNum);
    }
  };

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setEvaluating(true);

    const parsedId = gameId.trim() ? Number(gameId.trim()) : null;
    if (parsedId !== null && (!Number.isInteger(parsedId) || parsedId < 1)) {
      setEvaluating(false);
      setError("Saved Game ID must be a positive whole number.");
      return;
    }

    const parsedPlayers =
      maxPlayers.trim() !== "" ? Number(maxPlayers.trim()) : null;
    const mechanics = mechanicsText
      .split(",")
      .map((item) => item.trim())
      .filter(Boolean);

    try {
      const response = await evaluateGame({
        game_id: parsedId,
        title: title.trim() || null,
        description: description.trim() || null,
        genre: genre.trim() || null,
        difficulty: difficulty.trim() || null,
        max_players:
          parsedPlayers !== null && !Number.isNaN(parsedPlayers)
            ? parsedPlayers
            : null,
        setting: setting.trim() || null,
        core_mechanics: mechanics,
        target_audience: targetAudience.trim() || null,
        check_duplicates: checkDuplicates,
      });
      setReport(response);
      if (parsedId !== null) {
        await loadEvalHistory(parsedId);
      }
    } catch (err) {
      setReport(null);
      setError(
        err instanceof ApiError
          ? err.detail
          : "Failed to evaluate game concept."
      );
    } finally {
      setEvaluating(false);
    }
  };

  const failedCheckItems = report?.checks.filter((c) => c.status === "fail") ?? [];

  return (
    <div className="section-stack">
      <PageHeader
        eyebrow="Quality Assurance"
        title="Content Evaluation"
        description="Deterministic rule-based checks (0–100) and lexical duplicate detection against stored concepts."
      />

      <div className="banner neutral">
        <strong>Scope note:</strong> Evaluation is strictly rule-based (schema completeness,
        constraints, basic text heuristics, and token similarity). It does not prove actual
        gameplay fun, balance, or market performance.
      </div>

      <div className="two-col">
        <form className="panel form-grid" onSubmit={handleSubmit} noValidate>
          <h2 className="panel-title">Candidate Game Idea</h2>

          <div className="panel-subtle form-grid" style={{ gap: 10 }}>
            <div className="field">
              <label className="label" htmlFor="eval-picker-search">
                Load Saved Idea
              </label>
              <input
                id="eval-picker-search"
                className="input"
                placeholder="Search saved ideas by title, genre, or provider..."
                value={pickerSearch}
                onChange={(e) => setPickerSearch(e.target.value)}
              />
            </div>
            <div className="field">
              <label className="label" htmlFor="eval-picker-select">
                Select Saved Concept
              </label>
              <select
                id="eval-picker-select"
                className="select"
                value={gameId}
                onChange={(e) => void handleSelectSavedIdea(e.target.value)}
                disabled={savedLoading}
              >
                <option value="">
                  {savedLoading
                    ? "Loading saved ideas..."
                    : filteredIdeas.length === 0
                    ? "No saved ideas match"
                    : "— Unsaved / Custom idea —"}
                </option>
                {filteredIdeas.map((item) => (
                  <option key={item.id ?? item.title} value={String(item.id ?? "")}>
                    #{item.id} · {item.title} ({item.source === "gemini" ? "Gemini" : "Sample"} · {item.genre})
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="field">
            <label className="label" htmlFor="eval-game-id">
              Saved Game ID (Optional)
            </label>
            <input
              id="eval-game-id"
              className="input"
              type="number"
              min={1}
              placeholder="Leave blank to evaluate an unsaved idea"
              value={gameId}
              onChange={(e) => setGameId(e.target.value)}
            />
            <span className="helper-text">
              Links the saved report and excludes this record from self-matching.
            </span>
          </div>

          <div className="field">
            <label className="label" htmlFor="eval-title">
              Title
            </label>
            <input
              id="eval-title"
              className="input"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g., Echoes of Kepler"
            />
          </div>

          <div className="field">
            <label className="label" htmlFor="eval-description">
              Description
            </label>
            <textarea
              id="eval-description"
              className="textarea"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe the core premise, conflict, and player objective."
            />
          </div>

          <div className="form-row">
            <div className="field">
              <label className="label" htmlFor="eval-genre">
                Genre
              </label>
              <input
                id="eval-genre"
                className="input"
                value={genre}
                onChange={(e) => setGenre(e.target.value)}
              />
            </div>

            <div className="field">
              <label className="label" htmlFor="eval-difficulty">
                Difficulty
              </label>
              <input
                id="eval-difficulty"
                className="input"
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value)}
                placeholder="Easy, Normal, or Hard"
              />
            </div>
          </div>

          <div className="form-row">
            <div className="field">
              <label className="label" htmlFor="eval-players">
                Max Players
              </label>
              <input
                id="eval-players"
                className="input"
                type="number"
                value={maxPlayers}
                onChange={(e) => setMaxPlayers(e.target.value)}
              />
            </div>

            <div className="field">
              <label className="label" htmlFor="eval-game-id-spacer" style={{ opacity: 0, pointerEvents: "none" }} aria-hidden="true">
                &nbsp;
              </label>
              <div className="helper-text" style={{ height: 36, display: "flex", alignItems: "center" }}>
                Allowed range: 1 to 16 players
              </div>
            </div>
          </div>

          <div className="field">
            <label className="label" htmlFor="eval-mechanics">
              Core Mechanics (comma-separated)
            </label>
            <input
              id="eval-mechanics"
              className="input"
              value={mechanicsText}
              onChange={(e) => setMechanicsText(e.target.value)}
              placeholder="Sonar exploration, Puzzle decoding"
            />
          </div>

          <div className="field">
            <label className="label" htmlFor="eval-audience">
              Target Audience
            </label>
            <input
              id="eval-audience"
              className="input"
              value={targetAudience}
              onChange={(e) => setTargetAudience(e.target.value)}
              placeholder="e.g., Co-op puzzle players aged 13+"
            />
          </div>

          <div className="field">
            <label className="label" htmlFor="eval-setting">
              Setting
            </label>
            <input
              id="eval-setting"
              className="input"
              value={setting}
              onChange={(e) => setSetting(e.target.value)}
              placeholder="e.g., A frozen subsurface ocean on Kepler-442b"
            />
          </div>

          <label className="checkbox-row">
            <input
              type="checkbox"
              checked={checkDuplicates}
              onChange={(e) => setCheckDuplicates(e.target.checked)}
            />
            Check for duplicates against stored database ideas
          </label>

          {error && (
            <div className="banner error" role="alert">
              {error}
            </div>
          )}

          <div className="btn-row">
            <button
              type="submit"
              className="btn btn-primary"
              disabled={evaluating}
            >
              {evaluating ? "Evaluating..." : "Run Evaluation"}
            </button>
          </div>
        </form>

        <div className="section-stack">
          {!evaluating && !report && (
            <div className="panel">
              <EmptyState
                title="No report yet"
                description="Select a saved idea or enter a custom concept to inspect its deterministic quality report."
              />
            </div>
          )}

          {evaluating && (
            <div className="panel">
              <LoadingState label="Running quality checks..." />
            </div>
          )}

          {!evaluating && report && (
            <>
              <div className="panel">
                <div className="score-header">
                  <div>
                    <div className="meta-label">Overall Quality Score</div>
                    <div className="score-number" data-testid="eval-score">
                      {report.overall_score}
                      <span className="score-denom">/{report.max_score}</span>
                    </div>
                  </div>
                  <div style={{ display: "flex", gap: 6, alignItems: "center" }}>
                    {report.evaluation_id !== null && (
                      <span className="badge neutral mono">
                        Report #{report.evaluation_id}
                      </span>
                    )}
                    <StatusBadge status={report.status} />
                  </div>
                </div>

                <div className="bar-track" style={{ marginBottom: 12 }}>
                  <div
                    className={`bar-fill ${
                      report.status === "pass"
                        ? "pass"
                        : report.status === "fail"
                        ? "fail"
                        : "warn"
                    }`}
                    style={{
                      width: `${Math.min(
                        100,
                        Math.max(0, report.overall_score)
                      )}%`,
                    }}
                  />
                </div>

                <div className="meta-grid-4">
                  <div>
                    <div className="meta-label">Passed</div>
                    <div className="meta-value">{report.passed_checks.length}</div>
                  </div>
                  <div>
                    <div className="meta-label">Failed</div>
                    <div className="meta-value">{report.failed_checks.length}</div>
                  </div>
                  <div>
                    <div className="meta-label">Warnings</div>
                    <div className="meta-value">{report.warnings.length}</div>
                  </div>
                  <div>
                    <div className="meta-label">Duplicates</div>
                    <div className="meta-value">{report.duplicate_matches.length}</div>
                  </div>
                </div>
              </div>

              {failedCheckItems.length > 0 && (
                <div className="panel">
                  <div className="callout-critical">
                    <h2 className="panel-title" style={{ color: "var(--fail)" }}>
                      Failed Checks
                    </h2>
                    <ul className="detail-list">
                      {failedCheckItems.map((check) => (
                        <li key={check.check_id}>
                          <strong>{check.name}:</strong> {check.message}
                        </li>
                      ))}
                    </ul>
                  </div>
                </div>
              )}

              {report.duplicate_matches.length > 0 && (
                <div className="panel">
                  <h2 className="panel-title" style={{ marginBottom: 10 }}>
                    Duplicate Matches
                  </h2>
                  {report.duplicate_matches.map((match) => (
                    <div
                      key={`${match.matched_id ?? "ref"}-${match.matched_title}`}
                      className="record-item"
                    >
                      <div className="record-item-top" style={{ marginBottom: 4 }}>
                        <strong>
                          {match.matched_title}
                          {match.matched_id !== null
                            ? ` (ID #${match.matched_id})`
                            : ""}
                        </strong>
                        <span
                          className={`badge ${
                            match.match_type === "exact" ? "fail" : "warn"
                          }`}
                        >
                          {match.match_type} · {Math.round(match.similarity_score * 100)}%
                        </span>
                      </div>
                      <div className="helper-text">{match.reason}</div>
                    </div>
                  ))}
                </div>
              )}

              <div className="panel">
                <h2 className="panel-title" style={{ marginBottom: 10 }}>
                  Individual Checks
                </h2>
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr>
                        <th>Check</th>
                        <th>Status</th>
                        <th>Score</th>
                        <th>Details</th>
                      </tr>
                    </thead>
                    <tbody>
                      {report.checks.map((check) => (
                        <tr key={check.check_id}>
                          <td style={{ fontWeight: 500 }}>{check.name}</td>
                          <td>
                            <StatusBadge status={check.status} />
                          </td>
                          <td className="mono" style={{ whiteSpace: "nowrap" }}>
                            {check.score}/{check.max_score}
                          </td>
                          <td style={{ color: "var(--ink-secondary)" }}>
                            {check.message}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {(report.warnings.length > 0 || report.suggestions.length > 0) && (
                <div className="panel section-stack" style={{ gap: 14 }}>
                  {report.warnings.length > 0 && (
                    <div className="callout-warn">
                      <h2 className="panel-title">Warnings</h2>
                      <ul className="detail-list">
                        {report.warnings.map((warning) => (
                          <li key={warning}>{warning}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {report.suggestions.length > 0 && (
                    <div className="callout-info">
                      <h2 className="panel-title">Improvement Suggestions</h2>
                      <ul className="detail-list">
                        {report.suggestions.map((suggestion) => (
                          <li key={suggestion}>{suggestion}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}

              {report.limitations.length > 0 && (
                <div className="panel">
                  <h2 className="panel-title">Evaluation Limitations</h2>
                  <ul className="detail-list" style={{ color: "var(--ink-secondary)" }}>
                    {report.limitations.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}

          {selectedHistory.length > 0 && (
            <div className="panel">
              <div className="panel-header">
                <h2 className="panel-title">Saved Idea Evaluation History</h2>
                <span className="badge neutral">{selectedHistory.length}</span>
              </div>
              {selectedHistory.map((ev) => (
                <div key={ev.id} className="record-item">
                  <div className="record-item-top">
                    <strong>
                      Report #{ev.id} · {ev.overall_score}/{ev.max_score}
                    </strong>
                    <StatusBadge status={ev.status} />
                  </div>
                  <div className="helper-text" style={{ marginTop: 4 }}>
                    {formatDateTime(ev.created_at)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
