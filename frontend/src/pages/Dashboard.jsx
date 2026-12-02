import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api";
import { useAuth } from "../AuthContext";
import { fmtDate, fmtSize } from "../format";
import Skeleton from "../Skeleton";
import StatusBadge from "../StatusBadge";

export default function Dashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    try {
      setData(await apiRequest("/api/dashboard"));
      setError("");
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const busy = data && data.processing > 0;
  useEffect(() => {
    if (!busy) return;
    const timer = setInterval(load, 3000);
    return () => clearInterval(timer);
  }, [busy, load]);

  const cards = [
    ["Total documents", data?.total_documents],
    ["Ready for questions", data?.completed],
    ["Processing", data?.processing],
    ["Failed", data?.failed],
    ["Questions asked", data?.questions_asked],
    ["Storage used", data ? fmtSize(data.storage_bytes) : undefined],
  ];

  return (
    <div>
      <h1 className="page-title">Welcome, {user.full_name} 👋</h1>
      <p className="muted">Here is what is in your library.</p>

      {error && <div className="alert error">{error}</div>}

      <div className="cards">
        {cards.map(([label, value]) => (
          <div key={label} className="stat">
            <div className="muted small">{label}</div>
            <div className="num">
              {value === undefined ? (
                <span className="skeleton" style={{ display: "inline-block", width: 56, height: 28 }} />
              ) : (
                value
              )}
            </div>
          </div>
        ))}
      </div>

      <div className="quick">
        <Link className="sbtn primary" to="/upload">⬆️ Upload documents</Link>
        <Link className="sbtn" to="/chat">💬 Ask a question</Link>
      </div>

      <div className="two-col">
        <div className="panel">
          <h3 style={{ marginTop: 0 }}>Recent uploads</h3>
          {!data && !error && <Skeleton rows={4} />}
          {data && data.recent_documents.length === 0 && (
            <p className="muted">
              Nothing here yet. <Link to="/upload">Upload a document</Link> to get started.
            </p>
          )}
          {data?.recent_documents.map((d) => (
            <div key={d.id} className="recent-row">
              <span className="ellipsis" title={d.filename}>{d.filename}</span>
              <span className="muted small">{fmtDate(d.created_at)}</span>
              <StatusBadge status={d.status} />
            </div>
          ))}
        </div>

        <div className="panel">
          <h3 style={{ marginTop: 0 }}>Recent chats</h3>
          {!data && !error && <Skeleton rows={4} />}
          {data && data.recent_conversations.length === 0 && (
            <p className="muted">
              No chats yet. <Link to="/chat">Start one</Link>.
            </p>
          )}
          {data?.recent_conversations.map((c) => (
            <Link key={c.id} to={`/chat?c=${c.id}`} className="recent-row linkrow">
              <span className="ellipsis" title={c.title}>{c.title}</span>
              <span className="muted small">{c.message_count} messages</span>
              <span className="muted small">{fmtDate(c.created_at)}</span>
            </Link>
          ))}
        </div>
      </div>
    </div>
  );
}