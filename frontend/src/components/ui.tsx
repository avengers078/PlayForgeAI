import type { ReactNode } from "react";

export function formatEvalStatus(status: string): string {
  if (status === "needs_improvement") return "Needs Improvement";
  if (status === "pass") return "Pass";
  if (status === "warn") return "Warning";
  return "Fail";
}

interface PageHeaderProps {
  eyebrow?: string;
  title: string;
  description: string;
  actions?: ReactNode;
}

export function PageHeader({ eyebrow, title, description, actions }: PageHeaderProps) {
  return (
    <div className="page-header">
      <div>
        {eyebrow && <div className="page-eyebrow">{eyebrow}</div>}
        <h1 className="page-title">{title}</h1>
        <p className="page-description">{description}</p>
      </div>
      {actions && <div className="btn-row">{actions}</div>}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  return <span className={`badge ${status}`}>{formatEvalStatus(status)}</span>;
}

export function ProviderBadge({ source }: { source: string }) {
  const isGemini = source === "gemini";
  return (
    <span className={`badge ${isGemini ? "gemini" : "sample"}`}>
      {isGemini ? "Gemini" : "Sample"}
    </span>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title?: string;
  description: string;
  action?: ReactNode;
}) {
  return (
    <div className="state-box">
      {title && <div className="state-box-title">{title}</div>}
      <div>{description}</div>
      {action && (
        <div className="btn-row" style={{ justifyContent: "center", marginTop: 12 }}>
          {action}
        </div>
      )}
    </div>
  );
}

export function LoadingState({ label }: { label: string }) {
  return <div className="state-box">{label}</div>;
}
