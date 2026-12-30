import { Link } from "react-router-dom";

export function NotFoundView() {
  return (
    <div className="section-stack">
      <div className="panel state-box" style={{ padding: "64px 24px" }}>
        <div
          className="mono"
          style={{
            color: "var(--accent)",
            fontWeight: 600,
            marginBottom: 8,
          }}
        >
          404
        </div>
        <h1 className="page-title" style={{ marginBottom: 8 }}>
          Page Not Found
        </h1>
        <p className="page-description" style={{ marginBottom: 20 }}>
          The requested route does not exist in PlayForge AI.
        </p>
        <Link to="/" className="btn btn-primary">
          Return to Overview
        </Link>
      </div>
    </div>
  );
}
