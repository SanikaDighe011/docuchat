import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "./AuthContext";

const LINKS = [
  ["/dashboard", "🏠", "Dashboard"],
  ["/chat", "💬", "Chat"],
  ["/upload", "⬆️", "Upload"],
  ["/documents", "📁", "My Documents"],
  ["/profile", "👤", "Profile"],
  ["/settings", "⚙️", "Settings"],
];

export default function Layout() {
  const { user, logout } = useAuth();
  const [collapsed, setCollapsed] = useState(false);

  return (
    <div className="shell">
      <aside className={`sidebar ${collapsed ? "collapsed" : ""}`}>
        <div className="brand">
          <span className="label">📄 DocuChat</span>
          <button
            className="icon-btn"
            onClick={() => setCollapsed(!collapsed)}
            title="Collapse or expand the sidebar"
          >
            ☰
          </button>
        </div>

        {LINKS.map(([to, icon, label]) => (
          <NavLink
            key={to}
            to={to}
            className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}
            title={label}
          >
            <span>{icon}</span>
            <span className="label">{label}</span>
          </NavLink>
        ))}

        <div className="sidebar-bottom">
          <div className="label" style={{ marginBottom: 8 }}>
            {user.full_name}
            <div className="muted" style={{ margin: 0, fontSize: 12 }}>{user.email}</div>
          </div>
          <button className="nav-link logout" onClick={logout} title="Log out">
            <span>🚪</span>
            <span className="label">Log out</span>
          </button>
        </div>
      </aside>

      <main className="main">
        <Outlet />
      </main>
    </div>
  );
}