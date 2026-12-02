import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { apiRequest } from "../api";
import { fmtDate, fmtSize } from "../format";
import StatusBadge from "../StatusBadge";
import { useDocuments } from "../useDocuments";
import Skeleton from "../Skeleton";

const PAGE_SIZE = 8;

export default function Documents() {
  const { docs, loading, error, refresh } = useDocuments();
  const [search, setSearch] = useState("");
  const [type, setType] = useState("all");
  const [status, setStatus] = useState("all");
  const [sort, setSort] = useState("newest");
  const [page, setPage] = useState(1);

  const [viewing, setViewing] = useState(null);
  const [find, setFind] = useState("");
  const [toDelete, setToDelete] = useState(null);
  const [deleting, setDeleting] = useState(false);
  const [notice, setNotice] = useState("");

  const filtered = useMemo(() => {
    const list = docs.filter(
      (d) =>
        d.filename.toLowerCase().includes(search.toLowerCase()) &&
        (type === "all" || d.file_type === type) &&
        (status === "all" || d.status === status)
    );
    const sorters = {
      newest: (a, b) => b.id - a.id,
      oldest: (a, b) => a.id - b.id,
      name: (a, b) => a.filename.localeCompare(b.filename),
      size: (a, b) => b.size_bytes - a.size_bytes,
    };
    return [...list].sort(sorters[sort]);
  }, [docs, search, type, status, sort]);

  const pages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const current = Math.min(page, pages);
  const visible = filtered.slice((current - 1) * PAGE_SIZE, current * PAGE_SIZE);

  function change(setter) {
    return (e) => {
      setter(e.target.value);
      setPage(1);
    };
  }

  async function viewText(doc) {
    setFind("");
    setViewing({ filename: doc.filename, loading: true });
    try {
      setViewing(await apiRequest(`/api/documents/${doc.id}/text`));
    } catch (e) {
      setViewing({ filename: doc.filename, error: e.message });
    }
  }

  async function confirmDelete() {
    setDeleting(true);
    try {
      await apiRequest(`/api/documents/${toDelete.id}`, { method: "DELETE" });
      setNotice(`"${toDelete.filename}" was deleted.`);
      await refresh();
    } catch (e) {
      setNotice(e.message);
    }
    setDeleting(false);
    setToDelete(null);
  }

  const lines = viewing?.text ? viewing.text.split("\n") : [];
  const shown = find ? lines.filter((l) => l.toLowerCase().includes(find.toLowerCase())) : lines;

  return (
    <div>
      <h1 className="page-title">My documents</h1>
      <p className="muted">{docs.length} document(s) in your library.</p>

      {notice && <div className="alert info">{notice}</div>}
      {error && <div className="alert error">{error}</div>}

      <div className="toolbar">
        <input
          type="text"
          placeholder="Search by name..."
          value={search}
          onChange={change(setSearch)}
        />
        <select value={type} onChange={change(setType)}>
          <option value="all">All types</option>
          {["pdf", "docx", "txt", "csv", "xls", "xlsx"].map((t) => (
            <option key={t} value={t}>{t.toUpperCase()}</option>
          ))}
        </select>
        <select value={status} onChange={change(setStatus)}>
          <option value="all">All statuses</option>
          <option value="completed">Completed</option>
          <option value="processing">Processing</option>
          <option value="uploaded">Uploaded</option>
          <option value="failed">Failed</option>
        </select>
        <select value={sort} onChange={change(setSort)}>
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
          <option value="name">Name (A to Z)</option>
          <option value="size">Largest first</option>
        </select>
      </div>

      <div className="panel table-wrap">
        {loading ? (
                   <Skeleton rows={5} height={22} />
        ) : docs.length === 0 ? (
          <div className="empty">
            <div style={{ fontSize: 40 }}>📭</div>
            <p>No documents yet.</p>
            <Link to="/upload">Upload your first document</Link>
          </div>
        ) : filtered.length === 0 ? (
          <p className="muted">No documents match your search or filters.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Type</th>
                <th>Uploaded</th>
                <th>Size</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((d) => (
                <tr key={d.id}>
                  <td>
                    <strong>{d.filename}</strong>
                    {d.status === "failed" && d.error_message && (
                      <div className="err-text">{d.error_message}</div>
                    )}
                    {d.status === "processing" && <div className="muted small">{d.stage}</div>}
                  </td>
                  <td>{d.file_type.toUpperCase()}</td>
                  <td>{fmtDate(d.created_at)}</td>
                  <td>{fmtSize(d.size_bytes)}</td>
                  <td><StatusBadge status={d.status} /></td>
                  <td className="actions">
                    <button
                      className="sbtn"
                      disabled={d.status !== "completed"}
                      onClick={() => viewText(d)}
                    >
                      View text
                    </button>
                    <button className="sbtn danger" onClick={() => setToDelete(d)}>
                      Delete
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </div>

      {filtered.length > PAGE_SIZE && (
        <div className="pager">
          <button className="sbtn" disabled={current === 1} onClick={() => setPage(current - 1)}>
            Previous
          </button>
          <span>Page {current} of {pages}</span>
          <button className="sbtn" disabled={current === pages} onClick={() => setPage(current + 1)}>
            Next
          </button>
        </div>
      )}

      {viewing && (
        <div className="overlay" onClick={() => setViewing(null)}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <h3 style={{ margin: 0 }}>{viewing.filename}</h3>
              <button className="icon-btn" onClick={() => setViewing(null)}>✕</button>
            </div>
            {viewing.loading && <p className="muted">Loading text...</p>}
            {viewing.error && <div className="alert error">{viewing.error}</div>}
            {viewing.text !== undefined && (
              <>
                <input
                  type="text"
                  placeholder="Search inside the text..."
                  value={find}
                  onChange={(e) => setFind(e.target.value)}
                  style={{ marginBottom: 10 }}
                />
                {find && <small className="muted">{shown.length} matching line(s)</small>}
                {viewing.truncated && (
                  <small className="muted"> Showing only the first part of a very long text.</small>
                )}
                <pre className="text-view">{shown.join("\n") || "(nothing found)"}</pre>
              </>
            )}
          </div>
        </div>
      )}

      {toDelete && (
        <div className="overlay" onClick={() => !deleting && setToDelete(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3 style={{ marginTop: 0 }}>Delete this document?</h3>
            <p className="muted">
              "{toDelete.filename}" and its searchable data will be removed permanently.
            </p>
            <div className="modal-actions">
              <button className="sbtn" disabled={deleting} onClick={() => setToDelete(null)}>
                Cancel
              </button>
              <button className="sbtn danger solid" disabled={deleting} onClick={confirmDelete}>
                {deleting ? "Deleting..." : "Delete"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}