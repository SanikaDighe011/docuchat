import { useAuth } from "../AuthContext";

export default function Dashboard() {
  const { user, logout } = useAuth();

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="logo">📄 DocuChat</div>
        <h1>Welcome, {user.full_name} 👋</h1>
        <p className="muted">
          You are signed in as {user.email}. The real dashboard comes in a later phase.
        </p>
        <button className="btn" onClick={logout}>
          Log out
        </button>
      </div>
    </div>
  );
}