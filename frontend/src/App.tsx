import { useCallback, useEffect, useState } from "react";
import { BrowserRouter, Route, Routes, useNavigate } from "react-router-dom";
import { BrandMarkIcon, CloseIcon, MenuIcon } from "./components/Icons";
import { Sidebar } from "./components/Sidebar";
import { fetchHealth } from "./lib/api";
import type { GameIdeaResponse, HealthResponse } from "./types/api";
import { EvaluationView } from "./views/EvaluationView";
import { ExperimentLabView } from "./views/ExperimentLabView";
import { GeneratorView } from "./views/GeneratorView";
import { HistoryView } from "./views/HistoryView";
import { NotFoundView } from "./views/NotFoundView";
import { OverviewView } from "./views/OverviewView";

function AppLayout() {
  const navigate = useNavigate();
  const [mobileOpen, setMobileOpen] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [healthError, setHealthError] = useState(false);

  const [ideaToEvaluate, setIdeaToEvaluate] = useState<GameIdeaResponse | null>(
    null
  );
  const [historySelectedId, setHistorySelectedId] = useState<number | null>(
    null
  );

  useEffect(() => {
    let cancelled = false;
    fetchHealth()
      .then((data) => {
        if (!cancelled) {
          setHealth(data);
          setHealthError(false);
        }
      })
      .catch(() => {
        if (!cancelled) {
          setHealthError(true);
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const handleEvaluateIdea = useCallback(
    (idea: GameIdeaResponse) => {
      setIdeaToEvaluate(idea);
      navigate("/evaluation");
    },
    [navigate]
  );

  const handleClearInitialIdea = useCallback(() => {
    setIdeaToEvaluate(null);
  }, []);

  const handleInspectHistoryItem = useCallback(
    (gameId: number) => {
      setHistorySelectedId(gameId);
      navigate("/history");
    },
    [navigate]
  );

  const handleClearHistorySelected = useCallback(() => {
    setHistorySelectedId(null);
  }, []);

  const supportedGenres = health?.supported_genres ?? [];

  return (
    <div className="app-shell">
      <header className="mobile-header">
        <div className="mobile-brand">
          <div className="brand-mark" aria-hidden="true" style={{ width: 24, height: 24 }}>
            <BrandMarkIcon size={13} />
          </div>
          <span>PlayForge AI</span>
        </div>
        <button
          type="button"
          className="btn btn-secondary btn-sm"
          aria-expanded={mobileOpen}
          onClick={() => setMobileOpen((prev) => !prev)}
        >
          {mobileOpen ? <CloseIcon size={14} /> : <MenuIcon size={14} />}
          <span>{mobileOpen ? "Close" : "Menu"}</span>
        </button>
      </header>

      <Sidebar
        health={health}
        healthError={healthError}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <main className="main-content">
        <Routes>
          <Route
            path="/"
            element={
              <OverviewView
                onOpenGenerator={() => navigate("/generator")}
                onInspectHistoryItem={handleInspectHistoryItem}
              />
            }
          />
          <Route
            path="/generator"
            element={
              <GeneratorView
                supportedGenres={supportedGenres}
                aiConfigured={health ? health.ai_provider_configured : null}
                onEvaluateIdea={handleEvaluateIdea}
              />
            }
          />
          <Route
            path="/evaluation"
            element={
              <EvaluationView
                initialIdea={ideaToEvaluate}
                onClearInitial={handleClearInitialIdea}
              />
            }
          />
          <Route
            path="/history"
            element={
              <HistoryView
                supportedGenres={supportedGenres}
                initialSelectedId={historySelectedId}
                onClearInitialSelected={handleClearHistorySelected}
                onEvaluateIdea={handleEvaluateIdea}
              />
            }
          />
          <Route
            path="/experiments"
            element={<ExperimentLabView supportedGenres={supportedGenres} />}
          />
          <Route path="*" element={<NotFoundView />} />
        </Routes>
      </main>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <AppLayout />
    </BrowserRouter>
  );
}
