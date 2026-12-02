import { useState } from "react";
import { apiRequest } from "../api";
import { useAuth } from "../AuthContext";
import { fmtDate } from "../format";

export default function Profile() {
  const { user, updateUser } = useAuth();
  const [name, setName] = useState(user.full_name);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  async function save(e) {
    e.preventDefault();
    setError("");
    setSaved(false);
    if (name.trim().length < 2) {
      setError("Please enter your full name.");
      return;
    }
    setSaving(true);
    try {
      const updated = await apiRequest("/api/account/profile", {
        method: "PATCH",
        body: JSON.stringify({ full_name: name }),
      });
      updateUser(updated);
      setName(updated.full_name);
      setSaved(true);
    } catch (err) {
      setError(err.message);
    }
    setSaving(false);
  }

  return (
    <div>
      <h1 className="page-title">Profile</h1>
      <p className="muted">Your account details.</p>

      <form className="panel narrow" onSubmit={save}>
        <label htmlFor="name" style={{ marginTop: 0 }}>Full name</label>
        <input
          id="name"
          type="text"
          value={name}
          onChange={(e) => {
            setName(e.target.value);
            setSaved(false);
          }}
          maxLength={100}
        />

        <label htmlFor="email">Email</label>
        <input id="email" type="text" value={user.email} disabled />
        <small className="muted">Your email is your sign-in name and can't be changed here.</small>

        <label>Member since</label>
        <div>{fmtDate(user.created_at)}</div>

        {error && <div className="alert error" style={{ marginTop: 14 }}>{error}</div>}
        {saved && <div className="alert info" style={{ marginTop: 14 }}>Your name was updated.</div>}

        <button className="btn" type="submit" disabled={saving || name.trim() === user.full_name}>
          {saving ? "Saving..." : "Save changes"}
        </button>
      </form>
    </div>
  );
}