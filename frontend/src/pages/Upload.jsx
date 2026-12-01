import { useRef, useState } from "react";
import { apiRequest } from "../api";
import StatusBadge from "../StatusBadge";
import { useDocuments } from "../useDocuments";

const ALLOWED = ["pdf", "txt", "docx", "csv", "xls", "xlsx"];
const MAX_MB = 25;
const STAGES = [
  "File uploaded",
  "Extracting text",
  "OCR processing",
  "Chunking text",
  "Generating embeddings",
  "Indexing in vector database",
  "Ready for questions",
];

function stepsFor(doc) {
  // OCR only applies to PDFs
  return STAGES.filter((s) => s !== "OCR processing" || doc.file_type === "pdf");
}

function percent(doc) {
  if (doc.status === "completed" || doc.status === "failed") return 100;
  const steps = stepsFor(doc);
  const i = Math.max(steps.indexOf(doc.stage), 0);
  return Math.round(((i + 1) / steps.length) * 100);
}

export default function Upload() {
  const { docs, refresh } = useDocuments();
  const inputRef = useRef(null);
  const [over, setOver] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [problems, setProblems] = useState([]);
  const [ids, setIds] = useState([]);

  async function handleFiles(fileList) {
    const bad = [];
    const good = [];
    for (const f of Array.from(fileList)) {
      const ext = f.name.split(".").pop().toLowerCase();
      if (!ALLOWED.includes(ext)) bad.push(`${f.name}: unsupported file type`);
      else if (f.size === 0) bad.push(`${f.name}: the file is empty`);
      else if (f.size > MAX_MB * 1024 * 1024) bad.push(`${f.name}: larger than ${MAX_MB} MB`);
      else good.push(f);
    }
    setProblems(bad);
    if (good.length === 0) return;

    const form = new FormData();
    good.forEach((f) => form.append("files", f));

    setUploading(true);
    try {
      const data = await apiRequest("/api/documents/upload", { method: "POST", body: form });
      setIds((prev) => [...data.documents.map((d) => d.id), ...prev]);
      setProblems([...bad, ...data.rejected.map((r) => `${r.filename}: ${r.reason}`)]);
      await refresh();
    } catch (e) {
      setProblems([...bad, e.message]);
    }
    setUploading(false);
  }

  const recent = docs.filter((d) => ids.includes(d.id));

  return (
    <div>
      <h1 className="page-title">Upload documents</h1>
      <p className="muted">PDF (including scanned), DOCX, TXT, CSV, XLS and XLSX. Up to {MAX_MB} MB each.</p>

      <div
        className={`dropzone ${over ? "over" : ""}`}
        onClick={() => inputRef.current.click()}
        onDragOver={(e) => {
          e.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault();
          setOver(false);
          handleFiles(e.dataTransfer.files);
        }}
      >
        <div style={{ fontSize: 36 }}>📤</div>
        <strong>{uploading ? "Uploading..." : "Drag and drop files here"}</strong>
        <p className="muted" style={{ margin: "6px 0 0" }}>or click to browse</p>
        <input
          ref={inputRef}
          type="file"
          multiple
          hidden
          accept=".pdf,.txt,.docx,.csv,.xls,.xlsx"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
        />
      </div>

      {problems.length > 0 && (
        <div className="alert error" style={{ marginTop: 14 }}>
          {problems.map((p) => (
            <div key={p}>{p}</div>
          ))}
        </div>
      )}

      {recent.length > 0 && (
        <div className="panel">
          <h3 style={{ marginTop: 0 }}>Processing</h3>
          {recent.map((d) => {
            const steps = stepsFor(d);
            const idx = steps.indexOf(d.stage);
            return (
              <div key={d.id} className="doc-row">
                <div className="doc-head">
                  <strong>{d.filename}</strong>
                  <StatusBadge status={d.status} />
                </div>
                <div className="bar">
                  <div
                    className={`bar-fill ${d.status === "failed" ? "failed" : ""}`}
                    style={{ width: `${percent(d)}%` }}
                  />
                </div>
                <div className="steps">
                  {steps.map((s, i) => {
                    let state = "";
                    if (d.status === "completed" || i < idx) state = "done";
                    else if (i === idx) state = d.status === "failed" ? "bad" : "active";
                    return (
                      <span key={s} className={`step ${state}`}>
                        {s}
                      </span>
                    );
                  })}
                </div>
                {d.status === "failed" && d.error_message && (
                  <div className="alert error" style={{ marginTop: 8 }}>{d.error_message}</div>
                )}
                {d.status === "completed" && d.used_ocr && (
                  <small className="muted">OCR was used on this file.</small>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}