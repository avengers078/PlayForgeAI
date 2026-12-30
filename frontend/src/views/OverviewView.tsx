import { useCallback, useEffect, useState } from "react";
import { RefreshIcon } from "../components/Icons";
import {
  EmptyState,
  LoadingState,
  PageHeader,
  ProviderBadge,
} from "../components/ui";
import {
  ApiError,
  fetchHistory,
  fetchHistoryStats,
  formatDateTime,
} from "../lib/api";
import type { GameIdeaResponse, HistoryStatsResponse } from "../types/api";

interface OverviewViewProps {
  onOpenGenerator: () => void;
  onInspectHistoryItem: (gameId: number) => void;
}

export function OverviewView({
  onOpenGenerator,
  onInspectHistoryItem,
}: OverviewViewProps) {
  const [stats, setStats] = useState<HistoryStatsResponse | null>(null);
  const [recent, setRecent] = useState<GameIdeaResponse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [statsData, historyData] = await Promise.all([
        fetchHistoryStats(),
        fetchHistory({ limit: 5, offset: 0 }),
      ]);
      setStats(statsData);
      setRecent(historyData.items);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "Failed to load dashboard statistics."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const totalEvals = stats?.evaluation_count ?? 0;
  const pct = (count: number) =>
    totalEvals > 0 ? Math.round((count / totalEvals) * 100) : 0;

  return (
    <div className="section-stack">
      <PageHeader
        eyebrow="Studio Overview"
        title="Overview"
        description="Live generation volume, evaluation outcomes, and recent activity from SQLite."
        actions={
          <>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => void loadData()}
              disabled={loading}
            >
              <RefreshIcon size={13} />
              <span>Refresh</span>
            </button>
            <button
              type="button"
              className="btn btn-primary"
              onClick={onOpenGenerator}
            >
              Generate Idea
            </button>
          </>
        }
      />

      {error && (
        <div className="banner error" role="alert">
          {error}
        </div>
      )}

      {loading && !stats && (
        <div className="panel">
          <LoadingState label="Loading database statistics..." />
        </div>
      )}

      {stats && (
        <>
          <div className="metrics-strip">
            <div className="metric-cell">
              <div className="metric-label">Total Generated Ideas</div>
              <div className="metric-value" data-testid="stat-total-ideas">
                {stats.total_ideas}
              </div>
              <div className="metric-sub">Persisted records</div>
            </div>

            <div className="metric-cell">
              <div className="metric-label">Gemini Ideas</div>
              <div className="metric-value" data-testid="stat-gemini-count">
                {stats.gemini_count}
              </div>
              <div className="metric-sub">Google Gen AI SDK</div>
            </div>

            <div className="metric-cell">
              <div className="metric-label">Sample Ideas</div>
              <div className="metric-value" data-testid="stat-sample-count">
                {stats.sample_count}
              </div>
              <div className="metric-sub">Local template engine</div>
            </div>

            <div className="metric-cell">
              <div className="metric-label">Total Evaluations</div>
              <div className="metric-value" data-testid="stat-eval-count">
                {stats.evaluation_count}
              </div>
              <div className="metric-sub">Historical reports</div>
            </div>

            <div className="metric-cell">
              <div className="metric-label">Average Score</div>
              <div className="metric-value" data-testid="stat-avg-score">
                {stats.average_evaluation_score !== null
                  ? stats.average_evaluation_score.toFixed(1)
                  : "—"}
              </div>
              <div className="metric-sub">Deterministic (0–100)</div>
            </div>
          </div>

          <div className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Evaluation Status Distribution</h2>
                <p className="panel-subtitle">
                  Rule-based quality outcomes across all saved evaluation reports
                </p>
              </div>
              <span className="badge neutral">{totalEvals} total</span>
            </div>

            {totalEvals === 0 ? (
              <EmptyState
                title="No evaluations yet"
                description="No evaluations recorded yet. Run an evaluation to populate status distribution."
              />
            ) : (
              <div className="distribution-list">
                <div className="distribution-row">
                  <span className="distribution-label">Pass</span>
                  <div className="bar-track" aria-hidden="true">
                    <div
                      className="bar-fill pass"
                      style={{ width: `${pct(stats.status_counts.pass ?? 0)}%` }}
                    />
                  </div>
                  <span className="distribution-count">
                    {stats.status_counts.pass ?? 0}
                  </span>
                </div>

                <div className="distribution-row">
                  <span className="distribution-label">Needs Improvement</span>
                  <div className="bar-track" aria-hidden="true">
                    <div
                      className="bar-fill warn"
                      style={{
                        width: `${pct(
                          stats.status_counts.needs_improvement ?? 0
                        )}%`,
                      }}
                    />
                  </div>
                  <span className="distribution-count">
                    {stats.status_counts.needs_improvement ?? 0}
                  </span>
                </div>

                <div className="distribution-row">
                  <span className="distribution-label">Fail</span>
                  <div className="bar-track" aria-hidden="true">
                    <div
                      className="bar-fill fail"
                      style={{ width: `${pct(stats.status_counts.fail ?? 0)}%` }}
                    />
                  </div>
                  <span className="distribution-count">
                    {stats.status_counts.fail ?? 0}
                  </span>
                </div>
              </div>
            )}
          </div>

          <div className="panel">
            <div className="panel-header">
              <div>
                <h2 className="panel-title">Recent Generation Activity</h2>
                <p className="panel-subtitle">
                  Click any record to inspect full details and evaluation history
                </p>
              </div>
            </div>

            {recent.length === 0 ? (
              <EmptyState
                title="Workspace is empty"
                description="No generated ideas stored yet. Use AI Generator to create your first game concept."
                action={
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={onOpenGenerator}
                  >
                    Open AI Generator
                  </button>
                }
              />
            ) : (
              <div className="table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>ID</th>
                      <th>Title</th>
                      <th>Genre</th>
                      <th>Difficulty</th>
                      <th>Provider</th>
                      <th>Created</th>
                    </tr>
                  </thead>
                  <tbody>
                    {recent.map((item) => (
                      <tr
                        key={item.id ?? item.title}
                        className={item.id ? "clickable" : undefined}
                        onClick={() => {
                          if (item.id) onInspectHistoryItem(item.id);
                        }}
                      >
                        <td className="mono" style={{ color: "var(--ink-muted)" }}>
                          {item.id ? `#${item.id}` : "—"}
                        </td>
                        <td style={{ fontWeight: 500 }}>{item.title}</td>
                        <td>{item.genre}</td>
                        <td>{item.difficulty}</td>
                        <td>
                          <ProviderBadge source={item.source} />
                        </td>
                        <td style={{ color: "var(--ink-secondary)" }}>
                          {formatDateTime(item.created_at)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
