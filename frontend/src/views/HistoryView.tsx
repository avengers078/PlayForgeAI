import { useCallback, useEffect, useMemo, useState } from "react";
import {
  EmptyState,
  LoadingState,
  PageHeader,
  ProviderBadge,
  StatusBadge,
} from "../components/ui";
import {
  ApiError,
  fetchHistory,
  fetchHistoryDetail,
  formatDateTime,
} from "../lib/api";
import type {
  GameHistoryDetailResponse,
  GameIdeaResponse,
  ProviderType,
} from "../types/api";

interface HistoryViewProps {
  supportedGenres: string[];
  initialSelectedId: number | null;
  onClearInitialSelected: () => void;
  onEvaluateIdea: (idea: GameIdeaResponse) => void;
}

const PAGE_SIZE = 5;
const FALLBACK_GENRES = ["Sci-Fi", "Fantasy", "Mystery", "Cyberpunk", "Survival"];

export function HistoryView({
  supportedGenres,
  initialSelectedId,
  onClearInitialSelected,
  onEvaluateIdea,
}: HistoryViewProps) {
  const genres = supportedGenres.length > 0 ? supportedGenres : FALLBACK_GENRES;

  const [searchQuery, setSearchQuery] = useState("");
  const [genreFilter, setGenreFilter] = useState("");
  const [providerFilter, setProviderFilter] = useState<ProviderType | "">("");
  const [offset, setOffset] = useState(0);

  const [items, setItems] = useState<GameIdeaResponse[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<GameHistoryDetailResponse | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await fetchHistory({
        limit: PAGE_SIZE,
        offset,
        genre: genreFilter || undefined,
        provider: providerFilter || undefined,
      });
      setItems(data.items);
      setTotal(data.total);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : "Failed to load generation history."
      );
    } finally {
      setLoading(false);
    }
  }, [genreFilter, providerFilter, offset]);

  const loadDetail = useCallback(async (gameId: number) => {
    setSelectedId(gameId);
    setDetailLoading(true);
    setDetailError(null);
    try {
      const data = await fetchHistoryDetail(gameId);
      setDetail(data);
    } catch (err) {
      setDetail(null);
      setDetailError(
        err instanceof ApiError ? err.detail : "Failed to load game details."
      );
    } finally {
      setDetailLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadList();
  }, [loadList]);

  useEffect(() => {
    if (initialSelectedId !== null) {
      void loadDetail(initialSelectedId);
      onClearInitialSelected();
    }
  }, [initialSelectedId, loadDetail, onClearInitialSelected]);

  const visibleItems = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return items;
    return items.filter(
      (item) =>
        item.title.toLowerCase().includes(q) ||
        item.setting.toLowerCase().includes(q) ||
        item.core_mechanics.some((m) => m.toLowerCase().includes(q))
    );
  }, [items, searchQuery]);

  const handleGenreChange = (value: string) => {
    setGenreFilter(value);
    setOffset(0);
  };

  const handleProviderChange = (value: ProviderType | "") => {
    setProviderFilter(value);
    setOffset(0);
  };

  const hasPrev = offset > 0;
  const hasNext = offset + PAGE_SIZE < total;

  return (
    <div className="section-stack">
      <PageHeader
        eyebrow="Records"
        title="Generation History"
        description="Browse persisted concepts, filter by genre or provider, and inspect evaluation history."
        actions={
          <div className="toolbar">
            <input
              aria-label="Search current page"
              className="input"
              placeholder="Search title or setting..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            <select
              aria-label="Filter by genre"
              className="select"
              value={genreFilter}
              onChange={(e) => handleGenreChange(e.target.value)}
            >
              <option value="">All Genres</option>
              {genres.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
            <select
              aria-label="Filter by provider"
              className="select"
              value={providerFilter}
              onChange={(e) =>
                handleProviderChange(e.target.value as ProviderType | "")
              }
            >
              <option value="">All Providers</option>
              <option value="gemini">Gemini</option>
              <option value="sample">Sample</option>
            </select>
          </div>
        }
      />

      {error && (
        <div className="banner error" role="alert">
          {error}
        </div>
      )}

      <div className="two-col">
        <div className="panel">
          <div className="panel-header">
            <h2 className="panel-title">Stored Ideas</h2>
            <span className="badge neutral">{total} total</span>
          </div>

          {loading ? (
            <LoadingState label="Loading history..." />
          ) : visibleItems.length === 0 ? (
            <EmptyState
              title="No matching records"
              description="Try clearing filters or generate a new idea."
            />
          ) : (
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>ID</th>
                    <th>Title</th>
                    <th>Genre</th>
                    <th>Provider</th>
                  </tr>
                </thead>
                <tbody>
                  {visibleItems.map((item) => (
                    <tr
                      key={item.id ?? item.title}
                      className={`clickable ${
                        item.id !== null && item.id === selectedId
                          ? "selected"
                          : ""
                      }`}
                      onClick={() => {
                        if (item.id !== null) void loadDetail(item.id);
                      }}
                    >
                      <td className="mono" style={{ color: "var(--ink-muted)" }}>
                        #{item.id}
                      </td>
                      <td style={{ fontWeight: 500 }}>{item.title}</td>
                      <td>{item.genre}</td>
                      <td>
                        <ProviderBadge source={item.source} />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          <div className="pagination">
            <span>
              {total === 0
                ? "0 results"
                : `${offset + 1}–${Math.min(offset + items.length, total)} of ${total}`}
            </span>
            <div className="btn-row">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={!hasPrev || loading}
                onClick={() => setOffset(Math.max(0, offset - PAGE_SIZE))}
              >
                Previous
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={!hasNext || loading}
                onClick={() => setOffset(offset + PAGE_SIZE)}
              >
                Next
              </button>
            </div>
          </div>
        </div>

        <div className="panel">
          <h2 className="panel-title" style={{ marginBottom: 12 }}>
            Idea Details & Evaluations
          </h2>

          {detailLoading && <LoadingState label="Loading record details..." />}

          {detailError && (
            <div className="banner error" role="alert">
              {detailError}
            </div>
          )}

          {!detailLoading && !detailError && !detail && (
            <EmptyState
              title="No record selected"
              description="Select a game idea from the table to view its full details and evaluation history."
            />
          )}

          {!detailLoading && detail && (
            <div>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "flex-start",
                  gap: 12,
                }}
              >
                <h3 className="concept-title">{detail.game.title}</h3>
                <ProviderBadge source={detail.game.source} />
              </div>

              <p className="concept-body">
                {detail.game.description || detail.game.goal}
              </p>

              <div className="meta-grid">
                <div>
                  <div className="meta-label">Genre</div>
                  <div className="meta-value">{detail.game.genre}</div>
                </div>
                <div>
                  <div className="meta-label">Difficulty</div>
                  <div className="meta-value">{detail.game.difficulty}</div>
                </div>
                <div>
                  <div className="meta-label">Players</div>
                  <div className="meta-value">{detail.game.max_players}</div>
                </div>
              </div>

              <div style={{ marginBottom: 12 }}>
                <div className="meta-label">Created</div>
                <div style={{ marginTop: 4, color: "var(--ink-secondary)" }}>
                  {formatDateTime(detail.game.created_at)}
                </div>
              </div>

              <div style={{ marginBottom: 12 }}>
                <div className="meta-label">Setting</div>
                <div style={{ marginTop: 4 }}>{detail.game.setting}</div>
              </div>

              {detail.game.target_audience && (
                <div style={{ marginBottom: 12 }}>
                  <div className="meta-label">Target Audience</div>
                  <div style={{ marginTop: 4 }}>{detail.game.target_audience}</div>
                </div>
              )}

              <div style={{ marginBottom: 14 }}>
                <div className="meta-label">Core Mechanics</div>
                <div className="chip-list">
                  {detail.game.core_mechanics.map((mech) => (
                    <span key={mech} className="chip">
                      {mech}
                    </span>
                  ))}
                </div>
              </div>

              <div className="btn-row" style={{ marginBottom: 16 }}>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => onEvaluateIdea(detail.game)}
                >
                  Evaluate Again
                </button>
              </div>

              <div style={{ borderTop: "1px solid var(--border)", paddingTop: 14 }}>
                <div className="panel-header" style={{ marginBottom: 10 }}>
                  <h3 className="panel-title">Evaluation History</h3>
                  <span className="badge neutral">{detail.evaluations.length}</span>
                </div>

                {detail.evaluations.length === 0 ? (
                  <div className="helper-text">
                    No evaluations recorded for this idea yet.
                  </div>
                ) : (
                  detail.evaluations.map((ev) => (
                    <div key={ev.id} className="record-item">
                      <div className="record-item-top">
                        <strong>
                          Report #{ev.id} · {ev.overall_score}/{ev.max_score}
                        </strong>
                        <StatusBadge status={ev.status} />
                      </div>
                      <div className="helper-text" style={{ marginTop: 4 }}>
                        {formatDateTime(ev.created_at)} · Passed:{" "}
                        {ev.passed_checks.length} · Failed:{" "}
                        {ev.failed_checks.length} · Warnings:{" "}
                        {ev.warnings.length}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
