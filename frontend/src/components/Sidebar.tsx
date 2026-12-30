import { NavLink } from "react-router-dom";
import type { HealthResponse } from "../types/api";
import {
  BrandMarkIcon,
  EvaluationIcon,
  ExperimentIcon,
  GeneratorIcon,
  HistoryIcon,
  OverviewIcon,
} from "./Icons";

interface SidebarProps {
  health: HealthResponse | null;
  healthError: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

const NAV_ITEMS = [
  { to: "/", label: "Overview", end: true, Icon: OverviewIcon },
  { to: "/generator", label: "AI Generator", Icon: GeneratorIcon },
  { to: "/evaluation", label: "Content Evaluation", Icon: EvaluationIcon },
  { to: "/history", label: "Generation History", Icon: HistoryIcon },
  { to: "/experiments", label: "Experiment Lab", Icon: ExperimentIcon },
];

export function Sidebar({
  health,
  healthError,
  mobileOpen,
  onCloseMobile,
}: SidebarProps) {
  return (
    <aside className={`sidebar ${mobileOpen ? "open" : ""}`} aria-label="Main navigation">
      <div>
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <BrandMarkIcon size={15} />
          </div>
          <div>
            <div className="brand-name">PlayForge AI</div>
            <div className="brand-subtitle">Content Studio</div>
          </div>
        </div>

        <div className="nav-group-label">Workspace</div>
        <nav className="nav-list">
          {NAV_ITEMS.map(({ to, label, end, Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) => `nav-item ${isActive ? "active" : ""}`}
              onClick={onCloseMobile}
            >
              <Icon size={16} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
      </div>

      <div className="sidebar-footer">
        <div className="status-row">
          <div className="status-dot-group">
            <span
              className={`status-dot ${
                healthError ? "offline" : health ? "online" : ""
              }`}
              aria-hidden="true"
            />
            <span>
              {healthError
                ? "API offline"
                : health
                ? `API online · v${health.version}`
                : "Connecting..."}
            </span>
          </div>
        </div>
        {health && (
          <div className="status-row">
            <span style={{ color: "var(--ink-muted)" }}>Gemini</span>
            <span className={`badge ${health.ai_provider_configured ? "pass" : "neutral"}`}>
              {health.ai_provider_configured ? "Configured" : "Not configured"}
            </span>
          </div>
        )}
      </div>
    </aside>
  );
}
