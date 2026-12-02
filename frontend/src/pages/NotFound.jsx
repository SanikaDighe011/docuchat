import { Link } from "react-router-dom";

export default function NotFound() {
  return (
    <div className="auth-page">
      <div className="auth-card" style={{ textAlign: "center" }}>
        <div style={{ fontSize: 48 }}>🧭</div>
        <h1>Page not found</h1>
        <p className="muted">This page doesn't exist or was moved.</p>
        <Link className="btn btn-link" to="/dashboard">Go to the dashboard</Link>
      </div>
    </div>
  );
}