import { Link } from "react-router-dom";
import { useAuth } from "../AuthContext";
import { fmtDate } from "../format";
import StatusBadge from "../StatusBadge";
import { useDocuments } from "../useDocuments";

export default function Dashboard() {
  const { user } = useAuth();
  const { docs, loading } = useDocuments();

  const completed = docs.filter((d) => d.status === "completed").length;
  const processing = docs.filter((d) => d.status === "uploaded" || d.status === "processing").length;
  const failed = docs.filter((d) => d.status === "failed").length;

  const cards = [
    ["Total documents", docs.length],
    ["Ready for questions", completed],
    ["Processing", processing],
    ["Failed", failed],
  ];

  return (
    <div>
      <h1 className="page-title">Welcome, {user.full_name} 👋</h1>
      <p className="muted">Here is what is in your library.</p>

      <div className="cards">
        {cards.map(([label, value]) => (
          <div key={label} className="stat">
            <div className="muted small">{label}</div>
            <div className="num">{loading ? "-" : value}</div>
          </div>
        ))}
      </div>

      <div className="panel">
        <h3 style={{ marginTop: 0 }}>Recent uploads</h3>
        {docs.length === 0 ? (
          <p className="muted">
            Nothing here yet. <Link to="/upload">Upload a document</Link> to get started.
          </p>
        ) : (
          docs.slice(0, 5).map((d) => (
            <div key={d.id} className="recent-row">
              <span>{d.filename}</span>
              <span className="muted small">{fmtDate(d.created_at)}</span>
              <StatusBadge status={d.status} />
            </div>
          ))
        )}
      </div>
    </div>
  );
}