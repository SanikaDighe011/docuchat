import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api";
import { useAuth } from "../AuthContext";
import { fmtSize } from "../format";
import PasswordInput from "../PasswordInput";

export default function Settings() {
  const { logout } = useAuth();

  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [confirm, setConfirm] = useState("");
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  const [usage, setUsage] = useState(null);
  const [usageError, setUsageError] = useState("");

  useEffect(() => {
    apiRequest("/api/account/usage")
      .then(setUsage)
      .catch((e) => setUsageError(e.message));
  }, []);

  function validate() {
    if (next.length < 8) return "The new password must be at least 8 characters.";
    if (!/[A-Za-z]/.test(next)) return "The new password must contain a letter.";
    if (!/\d/.test(next)) return "The new password must contain a number.";
    if (next !== confirm) return "The new passwords do not match.";
    if (next === current) return "The new password must be different from the current one.";
    return "";
  }

  async function changePassword(e) {
    e.preventDefault();
    setDone(false);
    const problem = validate();
    if (problem) {
      setError(problem);
      return;
    }
    setError("");
    setSaving(true);
    try {
      await apiRequest("/api/account/password", {
        method: "POST",
        body: JSON.stringify({
          current_password: current,
          new_password: next,
          confirm_password: confirm,
        }),
      });
      setCurrent("");
      setNext("");
      setConfirm("");
      setDone(true);
    } catch (err) {
      setError(err.message);
    }
    setSaving(false);
  }

  const biggest = usage ? Math.max(1, ...usage.by_type.map((t) => t.bytes)) : 1;

  return (
    <div>
      <h1 className="page-title">Settings</h1>
      <p className="muted">Password, storage and sign out.</p>

      <form className="panel narrow" onSubmit={changePassword}>
        <h3 style={{ marginTop: 0 }}>Change password</h3>

        <label htmlFor="current" style={{ marginTop: 0 }}>Current password</label>
        <PasswordInput
          id="current"
          value={current}
          onChange={(e) => setCurrent(e.target.value)}
          placeholder="Your current password"
          autoComplete="current-password"
        />

        <label htmlFor="next">New password</label>
        <PasswordInput
          id="next"
          value={next}
          onChange={(e) => setNext(e.target.value)}
          placeholder="At least 8 characters, with a number"
          autoComplete="new-password"
        />

        <label htmlFor="confirm">Confirm new password</label>
        <PasswordInput
          id="confirm"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
          placeholder="Repeat the new password"
          autoComplete="new-password"
        />

        {error && <div className="alert error" style={{ marginTop: 14 }}>{error}</div>}
        {done && (
          <div className="alert info" style={{ marginTop: 14 }}>
            Your password was changed. Other devices stay signed in until their session expires.
          </div>
        )}

        <button className="btn" type="submit" disabled={saving}>
          {saving ? "Saving..." : "Change password"}
        </button>
      </form>

      <div className="panel narrow">
        <h3 style={{ marginTop: 0 }}>Storage</h3>
        {usageError && <div className="alert error">{usageError}</div>}
        {!usage && !usageError && <p className="muted">Loading...</p>}
        {usage && (
          <>
            <p style={{ margin: "0 0 12px" }}>
              <strong>{fmtSize(usage.total_bytes)}</strong> across{" "}
              <strong>{usage.total_documents}</strong> document(s). This counts your original
              uploaded files.
            </p>
            {usage.by_type.length === 0 && (
              <p className="muted">
                Nothing stored yet. <Link to="/upload">Upload a document</Link>.
              </p>
            )}
            {usage.by_type.map((t) => (
              <div key={t.file_type} className="usage-row">
                <span className="usage-label">{t.file_type.toUpperCase()}</span>
                <div className="usage-bar">
                  <div className="usage-fill" style={{ width: `${(t.bytes / biggest) * 100}%` }} />
                </div>
                <span className="muted small usage-size">
                  {fmtSize(t.bytes)} · {t.count} file(s)
                </span>
              </div>
            ))}
            <Link to="/documents" className="sbtn" style={{ display: "inline-block", marginTop: 12 }}>
              Manage documents
            </Link>
          </>
        )}
      </div>

      <div className="panel narrow">
        <h3 style={{ marginTop: 0 }}>Sign out</h3>
        <p className="muted">You'll need your email and password to sign back in.</p>
        <button className="sbtn danger" onClick={logout}>Log out</button>
      </div>
    </div>
  );
}