import { type FormEvent, useCallback, useEffect, useState } from "react";
import { EmptyState, LoadingState, PageHeader } from "../components/ui";
import {
  ApiError,
  addExperimentVariant,
  createExperiment,
  fetchExperimentComparison,
  fetchExperimentDetail,
  fetchExperimentFeedback,
  fetchExperiments,
  formatDateTime,
  generateForVariant,
  submitPlayerFeedback,
  updateExperimentStatus,
} from "../lib/api";
import type {
  DifficultyLevel,
  ExperimentComparisonResponse,
  ExperimentDetailResponse,
  ExperimentResponse,
  ExperimentStatus,
  FeedbackResponse,
  ProviderType,
} from "../types/api";

interface ExperimentLabViewProps {
  supportedGenres: string[];
}

const FALLBACK_GENRES = ["Sci-Fi", "Fantasy", "Mystery", "Cyberpunk", "Survival"];
const STATUSES: ExperimentStatus[] = ["Draft", "Running", "Completed", "Archived"];

function expStatusBadgeClass(status: string): string {
  if (status === "Running") return "pass";
  if (status === "Completed") return "gemini";
  if (status === "Archived") return "neutral";
  return "warn";
}

export function ExperimentLabView({ supportedGenres }: ExperimentLabViewProps) {
  const genres = supportedGenres.length > 0 ? supportedGenres : FALLBACK_GENRES;

  const [experiments, setExperiments] = useState<ExperimentResponse[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<ExperimentDetailResponse | null>(null);
  const [comparison, setComparison] = useState<ExperimentComparisonResponse | null>(null);
  const [feedbackList, setFeedbackList] = useState<FeedbackResponse[]>([]);
  const [detailLoading, setDetailLoading] = useState(false);

  // Create experiment form
  const [expName, setExpName] = useState("");
  const [expObjective, setExpObjective] = useState("");
  const [creatingExp, setCreatingExp] = useState(false);

  // Add variant form
  const [varName, setVarName] = useState("");
  const [varProvider, setVarProvider] = useState<ProviderType>("sample");
  const [varTemp, setVarTemp] = useState("0.7");
  const [varModel, setVarModel] = useState("");
  const [varPrompt, setVarPrompt] = useState("");
  const [addingVar, setAddingVar] = useState(false);

  // Generate for variant form
  const [genVariantId, setGenVariantId] = useState<string>("");
  const [genGenre, setGenGenre] = useState(genres[0]);
  const [genDifficulty, setGenDifficulty] = useState<DifficultyLevel>("Normal");
  const [genPlayers, setGenPlayers] = useState("1");
  const [genTheme, setGenTheme] = useState("");
  const [generating, setGenerating] = useState(false);

  // Feedback form
  const [fbGameId, setFbGameId] = useState<string>("");
  const [fbRating, setFbRating] = useState("4");
  const [fbWouldPlay, setFbWouldPlay] = useState("yes");
  const [fbTester, setFbTester] = useState("");
  const [fbComment, setFbComment] = useState("");
  const [submittingFb, setSubmittingFb] = useState(false);

  const loadExperiments = useCallback(async () => {
    setListLoading(true);
    setError(null);
    try {
      const items = await fetchExperiments();
      setExperiments(items);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to load experiments.");
    } finally {
      setListLoading(false);
    }
  }, []);

  const loadSelected = useCallback(async (id: number) => {
    setSelectedId(id);
    setDetailLoading(true);
    setError(null);
    try {
      const [det, comp, fb] = await Promise.all([
        fetchExperimentDetail(id),
        fetchExperimentComparison(id),
        fetchExperimentFeedback(id),
      ]);
      setDetail(det);
      setComparison(comp);
      setFeedbackList(fb);
      if (det.variants.length > 0) {
        setGenVariantId((prev) =>
          det.variants.some((v) => String(v.id) === prev)
            ? prev
            : String(det.variants[0].id)
        );
      } else {
        setGenVariantId("");
      }
      if (det.generated_ideas.length > 0) {
        setFbGameId((prev) =>
          det.generated_ideas.some((g) => String(g.id) === prev)
            ? prev
            : String(det.generated_ideas[0].id)
        );
      } else {
        setFbGameId("");
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to load experiment details.");
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadExperiments();
  }, [loadExperiments]);

  const handleCreateExperiment = async (e: FormEvent) => {
    e.preventDefault();
    if (!expName.trim()) {
      setError("Experiment name is required.");
      return;
    }
    setCreatingExp(true);
    setError(null);
    setNotice(null);
    try {
      const created = await createExperiment({
        name: expName.trim(),
        objective: expObjective.trim() || null,
        status: "Running",
      });
      setExpName("");
      setExpObjective("");
      await loadExperiments();
      await loadSelected(created.id);
      setNotice(`Created experiment "${created.name}".`);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to create experiment.");
    } finally {
      setCreatingExp(false);
    }
  };

  const handleStatusChange = async (newStatus: ExperimentStatus) => {
    if (!detail) return;
    setError(null);
    try {
      await updateExperimentStatus(detail.id, newStatus);
      await loadExperiments();
      await loadSelected(detail.id);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to update status.");
    }
  };

  const handleAddVariant = async (e: FormEvent) => {
    e.preventDefault();
    if (!detail) return;
    if (!varName.trim()) {
      setError("Variant name is required.");
      return;
    }
    const parsedTemp = Number(varTemp);
    if (Number.isNaN(parsedTemp) || parsedTemp < 0 || parsedTemp > 1.5) {
      setError("Temperature must be between 0.0 and 1.5.");
      return;
    }
    setAddingVar(true);
    setError(null);
    setNotice(null);
    try {
      await addExperimentVariant(detail.id, {
        name: varName.trim(),
        provider: varProvider,
        temperature: parsedTemp,
        model: varModel.trim() || null,
        prompt_template: varPrompt.trim() || null,
      });
      setVarName("");
      setVarPrompt("");
      setVarModel("");
      await Promise.all([loadExperiments(), loadSelected(detail.id)]);
      setNotice("Variant added with reproducible configuration snapshot.");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to add variant.");
    } finally {
      setAddingVar(false);
    }
  };

  const handleGenerateVariant = async (e: FormEvent) => {
    e.preventDefault();
    if (!detail || !genVariantId) {
      setError("Select a variant before generating.");
      return;
    }
    setGenerating(true);
    setError(null);
    setNotice(null);
    try {
      const res = await generateForVariant(detail.id, Number(genVariantId), {
        genre: genGenre,
        difficulty: genDifficulty,
        max_players: Number(genPlayers) || 1,
        theme: genTheme.trim() || null,
      });
      await loadSelected(detail.id);
      setFbGameId(String(res.game.id));
      setNotice(
        `Generated "${res.game.title}" (ID #${res.game.id}) and evaluated (${res.evaluation.overall_score}/100).`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Variant generation failed.");
    } finally {
      setGenerating(false);
    }
  };

  const handleSubmitFeedback = async (e: FormEvent) => {
    e.preventDefault();
    if (!detail || !fbGameId) {
      setError("Select a generated game idea to review.");
      return;
    }
    setSubmittingFb(true);
    setError(null);
    setNotice(null);
    try {
      await submitPlayerFeedback(Number(fbGameId), {
        rating: Number(fbRating),
        would_play: fbWouldPlay === "yes",
        tester_label: fbTester.trim() || null,
        comment: fbComment.trim() || null,
      });
      setFbComment("");
      await loadSelected(detail.id);
      setNotice("Player feedback recorded.");
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Failed to submit feedback.");
    } finally {
      setSubmittingFb(false);
    }
  };

  const isLocked = detail?.status === "Completed" || detail?.status === "Archived";

  return (
    <div className="section-stack">
      <PageHeader
        eyebrow="Experimentation"
        title="Experiment Lab"
        description="Compare generation variants with immutable config snapshots, rule-based scores, and real player feedback."
      />

      {error && (
        <div className="banner error" role="alert">
          {error}
        </div>
      )}
      {notice && (
        <div className="banner info" role="status">
          {notice}
        </div>
      )}

      <div className="two-col-sidebar">
        <div className="section-stack">
          <form className="panel form-grid" onSubmit={handleCreateExperiment}>
            <h2 className="panel-title">Create Experiment</h2>
            <div className="field">
              <label className="label" htmlFor="exp-name">
                Experiment Name
              </label>
              <input
                id="exp-name"
                className="input"
                placeholder="e.g., Sci-Fi Prompt Comparison"
                value={expName}
                onChange={(e) => setExpName(e.target.value)}
              />
            </div>
            <div className="field">
              <label className="label" htmlFor="exp-objective">
                Objective (Optional)
              </label>
              <input
                id="exp-objective"
                className="input"
                placeholder="e.g., Compare baseline vs structured prompt"
                value={expObjective}
                onChange={(e) => setExpObjective(e.target.value)}
              />
            </div>
            <div className="btn-row">
              <button type="submit" className="btn btn-primary" disabled={creatingExp}>
                {creatingExp ? "Creating..." : "Create Experiment"}
              </button>
            </div>
          </form>

          <div className="panel">
            <div className="panel-header">
              <h2 className="panel-title">Experiments</h2>
              <span className="badge neutral">{experiments.length}</span>
            </div>
            {listLoading ? (
              <LoadingState label="Loading experiments..." />
            ) : experiments.length === 0 ? (
              <EmptyState
                title="No experiments yet"
                description="Create one above to begin comparing variants."
              />
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Name</th>
                      <th>Status</th>
                      <th>Variants</th>
                    </tr>
                  </thead>
                  <tbody>
                    {experiments.map((exp) => (
                      <tr
                        key={exp.id}
                        className={`clickable ${exp.id === selectedId ? "selected" : ""}`}
                        onClick={() => void loadSelected(exp.id)}
                      >
                        <td style={{ fontWeight: 500 }}>{exp.name}</td>
                        <td>
                          <span className={`badge ${expStatusBadgeClass(exp.status)}`}>
                            {exp.status}
                          </span>
                        </td>
                        <td>{exp.variants.length}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </div>

        <div className="section-stack">
          {!detail && !detailLoading && (
            <div className="panel">
              <EmptyState
                title="No experiment selected"
                description="Select an experiment from the list to manage variants, generate ideas, collect feedback, and compare results."
              />
            </div>
          )}

          {detailLoading && (
            <div className="panel">
              <LoadingState label="Loading experiment..." />
            </div>
          )}

          {detail && !detailLoading && (
            <>
              <div className="panel">
                <div className="panel-header">
                  <div>
                    <h2 className="concept-title">{detail.name}</h2>
                    {detail.objective && (
                      <p className="helper-text" style={{ margin: "3px 0 0" }}>
                        {detail.objective}
                      </p>
                    )}
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                    <select
                      aria-label="Experiment status"
                      className="select"
                      style={{ width: "auto", minWidth: 128 }}
                      value={detail.status}
                      onChange={(e) =>
                        void handleStatusChange(e.target.value as ExperimentStatus)
                      }
                    >
                      {STATUSES.map((s) => (
                        <option key={s} value={s}>
                          {s}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {comparison && (
                  <>
                    {comparison.small_sample_warning && (
                      <div className="banner warning" style={{ marginBottom: 12 }}>
                        Small sample notice (n &lt; {comparison.small_sample_threshold}):
                        metrics are descriptive only and do not establish statistical significance.
                      </div>
                    )}
                    <div className="table-wrap">
                      <table className="data-table">
                        <thead>
                          <tr>
                            <th>Variant</th>
                            <th className="group-eval">Generated</th>
                            <th className="group-eval">Avg Eval Score</th>
                            <th className="group-feedback">Player Rating</th>
                            <th className="group-feedback">Would Play</th>
                          </tr>
                        </thead>
                        <tbody>
                          {comparison.variants.length === 0 ? (
                            <tr>
                              <td
                                colSpan={5}
                                style={{
                                  textAlign: "center",
                                  color: "var(--ink-secondary)",
                                  padding: 20,
                                }}
                              >
                                No variants added yet.
                              </td>
                            </tr>
                          ) : (
                            comparison.variants.map((v) => (
                              <tr key={v.variant_id}>
                                <td>
                                  <div style={{ fontWeight: 500 }}>{v.variant_name}</div>
                                  <div className="helper-text">
                                    {v.provider} · temp {v.temperature}
                                  </div>
                                </td>
                                <td>n={v.generated_count}</td>
                                <td>
                                  {v.average_evaluation_score !== null
                                    ? `${v.average_evaluation_score.toFixed(1)} (n=${v.evaluation_count})`
                                    : "— (n=0)"}
                                </td>
                                <td>
                                  {v.average_rating !== null
                                    ? `${v.average_rating.toFixed(1)}/5 (n=${v.feedback_count})`
                                    : "No feedback"}
                                </td>
                                <td>
                                  {v.would_play_rate !== null
                                    ? `${v.would_play_rate}% (n=${v.feedback_count})`
                                    : "—"}
                                </td>
                              </tr>
                            ))
                          )}
                        </tbody>
                      </table>
                    </div>
                    <div className="helper-text" style={{ marginTop: 10 }}>
                      Indigo columns show automated rule-based evaluation metrics; green
                      columns show real human player feedback.
                    </div>
                  </>
                )}
              </div>

              {!isLocked && (
                <form className="panel form-grid" onSubmit={handleAddVariant}>
                  <h3 className="panel-title">Add Variant</h3>
                  <div className="form-row">
                    <div className="field">
                      <label className="label" htmlFor="var-name">
                        Variant Name
                      </label>
                      <input
                        id="var-name"
                        className="input"
                        placeholder="e.g., Baseline Sample"
                        value={varName}
                        onChange={(e) => setVarName(e.target.value)}
                      />
                    </div>
                    <div className="field">
                      <label className="label" htmlFor="var-provider">
                        Provider
                      </label>
                      <select
                        id="var-provider"
                        className="select"
                        value={varProvider}
                        onChange={(e) => setVarProvider(e.target.value as ProviderType)}
                      >
                        <option value="sample">Sample (Local)</option>
                        <option value="gemini">Gemini</option>
                      </select>
                    </div>
                  </div>
                  <div className="form-row">
                    <div className="field">
                      <label className="label" htmlFor="var-temp">
                        Temperature (0.0–1.5)
                      </label>
                      <input
                        id="var-temp"
                        className="input"
                        type="number"
                        step="0.1"
                        min={0}
                        max={1.5}
                        value={varTemp}
                        onChange={(e) => setVarTemp(e.target.value)}
                      />
                    </div>
                    <div className="field">
                      <label className="label" htmlFor="var-model">
                        Model Override (Optional)
                      </label>
                      <input
                        id="var-model"
                        className="input"
                        placeholder="e.g., gemini-2.5-flash"
                        value={varModel}
                        onChange={(e) => setVarModel(e.target.value)}
                      />
                    </div>
                  </div>
                  <div className="field">
                    <label className="label" htmlFor="var-prompt">
                      Prompt Template / System Instruction (Optional)
                    </label>
                    <textarea
                      id="var-prompt"
                      className="textarea"
                      placeholder="Stored as an immutable config snapshot for reproducibility."
                      value={varPrompt}
                      onChange={(e) => setVarPrompt(e.target.value)}
                    />
                  </div>
                  <div className="btn-row">
                    <button type="submit" className="btn btn-secondary" disabled={addingVar}>
                      {addingVar ? "Adding..." : "Add Variant"}
                    </button>
                  </div>
                </form>
              )}

              {!isLocked && detail.variants.length > 0 && (
                <form className="panel form-grid" onSubmit={handleGenerateVariant}>
                  <h3 className="panel-title">Generate & Evaluate with Variant</h3>
                  <div className="form-row">
                    <div className="field">
                      <label className="label" htmlFor="gen-var-select">
                        Variant
                      </label>
                      <select
                        id="gen-var-select"
                        className="select"
                        value={genVariantId}
                        onChange={(e) => setGenVariantId(e.target.value)}
                      >
                        {detail.variants.map((v) => (
                          <option key={v.id} value={String(v.id)}>
                            {v.name} ({v.provider})
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="field">
                      <label className="label" htmlFor="gen-var-genre">
                        Genre
                      </label>
                      <select
                        id="gen-var-genre"
                        className="select"
                        value={genGenre}
                        onChange={(e) => setGenGenre(e.target.value)}
                      >
                        {genres.map((g) => (
                          <option key={g} value={g}>
                            {g}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>
                  <div className="form-row">
                    <div className="field">
                      <label className="label" htmlFor="gen-var-diff">
                        Difficulty
                      </label>
                      <select
                        id="gen-var-diff"
                        className="select"
                        value={genDifficulty}
                        onChange={(e) => setGenDifficulty(e.target.value as DifficultyLevel)}
                      >
                        <option value="Easy">Easy</option>
                        <option value="Normal">Normal</option>
                        <option value="Hard">Hard</option>
                      </select>
                    </div>
                    <div className="field">
                      <label className="label" htmlFor="gen-var-players">
                        Max Players
                      </label>
                      <input
                        id="gen-var-players"
                        className="input"
                        type="number"
                        min={1}
                        max={16}
                        value={genPlayers}
                        onChange={(e) => setGenPlayers(e.target.value)}
                      />
                    </div>
                  </div>
                  <div className="field">
                    <label className="label" htmlFor="gen-var-theme">
                      Theme (Optional)
                    </label>
                    <input
                      id="gen-var-theme"
                      className="input"
                      value={genTheme}
                      onChange={(e) => setGenTheme(e.target.value)}
                    />
                  </div>
                  <div className="btn-row">
                    <button type="submit" className="btn btn-primary" disabled={generating}>
                      {generating ? "Generating..." : "Generate & Evaluate"}
                    </button>
                  </div>
                </form>
              )}

              <form className="panel form-grid" onSubmit={handleSubmitFeedback}>
                <div className="panel-header" style={{ marginBottom: 4 }}>
                  <h3 className="panel-title">Submit Real Player Feedback</h3>
                  <span className="badge neutral">{feedbackList.length} recorded</span>
                </div>
                {detail.generated_ideas.length === 0 ? (
                  <div className="helper-text">
                    Generate at least one idea in this experiment to collect feedback.
                  </div>
                ) : (
                  <>
                    <div className="form-row">
                      <div className="field">
                        <label className="label" htmlFor="fb-game">
                          Generated Idea
                        </label>
                        <select
                          id="fb-game"
                          className="select"
                          value={fbGameId}
                          onChange={(e) => setFbGameId(e.target.value)}
                        >
                          {detail.generated_ideas.map((g) => (
                            <option key={g.id} value={String(g.id)}>
                              #{g.id} · {g.title}
                            </option>
                          ))}
                        </select>
                      </div>
                      <div className="field">
                        <label className="label" htmlFor="fb-rating">
                          Rating (1–5)
                        </label>
                        <select
                          id="fb-rating"
                          className="select"
                          value={fbRating}
                          onChange={(e) => setFbRating(e.target.value)}
                        >
                          {[5, 4, 3, 2, 1].map((n) => (
                            <option key={n} value={String(n)}>
                              {n} / 5
                            </option>
                          ))}
                        </select>
                      </div>
                    </div>
                    <div className="form-row">
                      <div className="field">
                        <label className="label" htmlFor="fb-would-play">
                          Would you play this game?
                        </label>
                        <select
                          id="fb-would-play"
                          className="select"
                          value={fbWouldPlay}
                          onChange={(e) => setFbWouldPlay(e.target.value)}
                        >
                          <option value="yes">Yes</option>
                          <option value="no">No</option>
                        </select>
                      </div>
                      <div className="field">
                        <label className="label" htmlFor="fb-tester">
                          Tester Label (Optional, non-identifying)
                        </label>
                        <input
                          id="fb-tester"
                          className="input"
                          placeholder="e.g., Tester-A"
                          value={fbTester}
                          onChange={(e) => setFbTester(e.target.value)}
                        />
                      </div>
                    </div>
                    <div className="field">
                      <label className="label" htmlFor="fb-comment">
                        Written Feedback (Optional)
                      </label>
                      <textarea
                        id="fb-comment"
                        className="textarea"
                        maxLength={500}
                        value={fbComment}
                        onChange={(e) => setFbComment(e.target.value)}
                      />
                    </div>
                    <div className="btn-row">
                      <button type="submit" className="btn btn-primary" disabled={submittingFb}>
                        {submittingFb ? "Submitting..." : "Submit Feedback"}
                      </button>
                    </div>
                  </>
                )}

                {feedbackList.length > 0 && (
                  <div
                    style={{
                      marginTop: 8,
                      borderTop: "1px solid var(--border)",
                      paddingTop: 12,
                    }}
                  >
                    <div className="meta-label" style={{ marginBottom: 8 }}>
                      Recorded Player Feedback (Real Submissions)
                    </div>
                    {feedbackList.map((fb) => (
                      <div key={fb.id} className="record-item">
                        <div className="record-item-top">
                          <strong>
                            Idea #{fb.game_idea_id} · {fb.rating}/5 ·{" "}
                            {fb.would_play ? "Would play" : "Would not play"}
                          </strong>
                          <span className="helper-text">
                            {fb.tester_label || "Anonymous"}
                          </span>
                        </div>
                        {fb.comment && (
                          <div style={{ marginTop: 4, fontSize: 13 }}>{fb.comment}</div>
                        )}
                        <div className="helper-text" style={{ marginTop: 4 }}>
                          {formatDateTime(fb.created_at)}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </form>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
