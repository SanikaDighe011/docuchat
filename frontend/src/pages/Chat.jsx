import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { apiRequest } from "../api";
import DataResult from "../DataResult";
import { useDocuments } from "../useDocuments";

// The saved text has "=== Page N ===" headings; pick out one page.
function pageText(full, page) {
  const parts = full.split(/=== Page (\d+) ===\n/);
  for (let i = 1; i < parts.length; i += 2) {
    if (Number(parts[i]) === page) return parts[i + 1].trim();
  }
  return full;
}

const TABLE_TYPES = ["csv", "xls", "xlsx"];

export default function Chat() {
  const { docs } = useDocuments();
  const ready = docs.filter((d) => d.status === "completed");
  const hasTable = ready.some((d) => TABLE_TYPES.includes(d.file_type));
  const examples = [
    "Summarize my documents",
    ...(hasTable ? ["Which columns have missing values?"] : []),
  ];

  const [conversations, setConversations] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState([]); // empty = all documents
  const [picker, setPicker] = useState(false);
  const [copiedId, setCopiedId] = useState(null);
  const [confirm, setConfirm] = useState(null);
  const [source, setSource] = useState(null);
  const bottomRef = useRef(null);
  const [params] = useSearchParams();

  // Only documents that are still ready count as selected
  const ids = selected.filter((id) => ready.some((d) => d.id === id));
  const documentIds = ids.length ? ids : null;

  const loadConversations = useCallback(async () => {
    try {
      setConversations(await apiRequest("/api/chat/conversations"));
    } catch (e) {
      setError(e.message);
    }
  }, []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  // Opening /chat?c=12 (a recent chat from the dashboard) loads that conversation
  useEffect(() => {
    const id = Number(params.get("c"));
    if (id) openConversation(id);
  }, [params]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

  function newChat() {
    setActiveId(null);
    setMessages([]);
    setInput("");
    setError("");
  }

  async function openConversation(id) {
    setError("");
    try {
      const data = await apiRequest(`/api/chat/conversations/${id}`);
      setActiveId(id);
      setMessages(data.messages);
    } catch (e) {
      setError(e.message);
    }
  }

  async function send(textOverride) {
    const text = (textOverride ?? input).trim();
    if (!text || sending) return;
    setError("");
    setSending(true);
    setInput("");

    const temp = { id: `tmp-${Date.now()}`, role: "user", content: text, sources: [] };
    setMessages((prev) => [...prev, temp]);

    try {
      const data = await apiRequest("/api/chat", {
        method: "POST",
        body: JSON.stringify({
          message: text,
          conversation_id: activeId,
          document_ids: documentIds,
        }),
      });
      setActiveId(data.conversation.id);
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== temp.id),
        data.user_message,
        data.assistant_message,
      ]);
      loadConversations();
    } catch (e) {
      setMessages((prev) => prev.filter((m) => m.id !== temp.id));
      setInput(text); // give the question back
      setError(e.message);
    }
    setSending(false);
  }

  async function regenerate() {
    if (!activeId || sending) return;
    setError("");
    setSending(true);
    try {
      const data = await apiRequest("/api/chat", {
        method: "POST",
        body: JSON.stringify({
          conversation_id: activeId,
          regenerate: true,
          document_ids: documentIds,
        }),
      });
      setMessages((prev) => {
        let lastUser = -1;
        prev.forEach((m, i) => {
          if (m.role === "user") lastUser = i;
        });
        return [...prev.slice(0, lastUser + 1), data.assistant_message];
      });
    } catch (e) {
      setError(e.message);
    }
    setSending(false);
  }

  async function copyAnswer(m) {
    try {
      await navigator.clipboard.writeText(m.content);
      setCopiedId(m.id);
      setTimeout(() => setCopiedId(null), 1500);
    } catch {
      setError("Could not copy. Select the text and press Ctrl + C.");
    }
  }

  async function openSource(s) {
    if (s.kind === "table") {
      setSource({ ...s }); // the calculation details are already in the snippet
      return;
    }
    setSource({ ...s, loading: true });
    try {
      const data = await apiRequest(`/api/documents/${s.document_id}/text`);
      setSource({ ...s, text: pageText(data.text, s.page) });
    } catch (e) {
      setSource({ ...s, error: e.message });
    }
  }

  async function runConfirm() {
    const action = confirm.action;
    setConfirm(null);
    try {
      if (action === "clear") {
        await apiRequest(`/api/chat/conversations/${activeId}/clear`, { method: "POST" });
        setMessages([]);
      } else {
        await apiRequest(`/api/chat/conversations/${activeId}`, { method: "DELETE" });
        newChat();
      }
      loadConversations();
    } catch (e) {
      setError(e.message);
    }
  }

  function toggle(id) {
    setSelected((prev) => (prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]));
  }

  function onKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      send();
    }
  }

  const lastAssistantId = [...messages].reverse().find((m) => m.role === "assistant")?.id;
  const label = ids.length ? `${ids.length} selected` : `All documents (${ready.length})`;

  return (
    <div className="chat-shell">
      <aside className="chat-list">
        <button className="sbtn primary" onClick={newChat}>＋ New chat</button>
        <div className="conv-items">
          {conversations.length === 0 && <p className="muted small">No chats yet.</p>}
          {conversations.map((c) => (
            <button
              key={c.id}
              className={`conv ${c.id === activeId ? "active" : ""}`}
              onClick={() => openConversation(c.id)}
              title={c.title}
            >
              {c.title}
            </button>
          ))}
        </div>
      </aside>

      <section className="chat-main">
        <div className="chat-top">
          <div>
            <button className="sbtn" onClick={() => setPicker(!picker)}>
              📄 {label} ▾
            </button>
          </div>
          {activeId && (
            <div>
              <button className="sbtn" onClick={() => setConfirm({
                action: "clear", title: "Clear this conversation?",
                text: "All messages in this chat will be removed. The chat itself stays.",
              })}>
                Clear
              </button>
              <button className="sbtn danger" onClick={() => setConfirm({
                action: "delete", title: "Delete this chat?",
                text: "The chat and all its messages will be removed permanently.",
              })}>
                Delete chat
              </button>
            </div>
          )}

          {picker && (
            <div className="picker-panel">
              <button
                className="sbtn"
                onClick={() => {
                  setSelected([]);
                  setPicker(false);
                }}
              >
                Use all documents
              </button>
              {ready.length === 0 && <p className="muted small">No documents are ready yet.</p>}
              {ready.map((d) => (
                <label key={d.id} className="check pick-item">
                  <input
                    type="checkbox"
                    checked={ids.includes(d.id)}
                    onChange={() => toggle(d.id)}
                  />
                  <span>
                    {TABLE_TYPES.includes(d.file_type) ? "📊 " : "📄 "}
                    {d.filename}
                  </span>
                </label>
              ))}
              <button className="sbtn primary" onClick={() => setPicker(false)}>Done</button>
            </div>
          )}
        </div>

        {error && <div className="alert error" style={{ margin: "10px 16px 0" }}>{error}</div>}

        <div className="chat-scroll">
          {ready.length === 0 && (
            <div className="alert info">
              You have no documents ready yet. <Link to="/upload">Upload one</Link> to start chatting.
            </div>
          )}

          {messages.length === 0 && !sending && (
            <div className="empty">
              <div style={{ fontSize: 40 }}>💬</div>
              <p>Ask a question about your documents or your tables.</p>
              <div className="examples">
                {examples.map((q) => (
                  <button key={q} className="chip" disabled={ready.length === 0} onClick={() => send(q)}>
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m) => (
            <div key={m.id} className={`msg ${m.role}`}>
              <div className="bubble">
                {m.role === "assistant" ? (
                  <div className="md">
                    <ReactMarkdown remarkPlugins={[remarkGfm]}>{m.content}</ReactMarkdown>
                  </div>
                ) : (
                  m.content
                )}

                {m.role === "assistant" && m.data && <DataResult data={m.data} />}

                {m.role === "assistant" && m.sources?.length > 0 && (
                  <div className="sources">
                    {m.sources.map((s) => (
                      <button key={s.n} className="chip" onClick={() => openSource(s)}>
                        {s.kind === "table"
                          ? `📊 ${s.filename} · how this was calculated`
                          : `[${s.n}] ${s.filename} · p.${s.page}`}
                      </button>
                    ))}
                  </div>
                )}

                {m.role === "assistant" && (
                  <div className="msg-actions">
                    <button className="sbtn" onClick={() => copyAnswer(m)}>
                      {copiedId === m.id ? "Copied ✓" : "Copy"}
                    </button>
                    {m.id === lastAssistantId && (
                      <button className="sbtn" disabled={sending} onClick={regenerate}>
                        Regenerate
                      </button>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}

          {sending && (
            <div className="msg assistant">
              <div className="bubble typing"><span /><span /><span /></div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <div className="chat-input">
          <textarea
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Ask about your documents... (Enter to send, Shift + Enter for a new line)"
            disabled={sending || ready.length === 0}
          />
          <button
            className="send-btn"
            onClick={() => send()}
            disabled={sending || !input.trim() || ready.length === 0}
          >
            Send
          </button>
        </div>
      </section>

      {source && (
        <div className="overlay" onClick={() => setSource(null)}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <h3 style={{ margin: 0 }}>
                {source.kind === "table"
                  ? `${source.filename} · calculation`
                  : `${source.filename} · page ${source.page}`}
              </h3>
              <button className="icon-btn" onClick={() => setSource(null)}>✕</button>
            </div>

            {source.kind === "table" ? (
              <>
                <p className="muted small">
                  The AI chose these steps. The numbers were calculated by the app from your file.
                </p>
                <pre className="text-view">{source.snippet}</pre>
              </>
            ) : (
              <>
                <p className="muted small">The passage the answer was based on:</p>
                <pre className="text-view" style={{ maxHeight: 120 }}>{source.snippet}</pre>
                <p className="muted small" style={{ marginTop: 14 }}>Full text of this page:</p>
                {source.loading && <p className="muted">Loading...</p>}
                {source.error && <div className="alert error">{source.error}</div>}
                {source.text !== undefined && <pre className="text-view">{source.text}</pre>}
              </>
            )}
          </div>
        </div>
      )}

      {confirm && (
        <div className="overlay" onClick={() => setConfirm(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3 style={{ marginTop: 0 }}>{confirm.title}</h3>
            <p className="muted">{confirm.text}</p>
            <div className="modal-actions">
              <button className="sbtn" onClick={() => setConfirm(null)}>Cancel</button>
              <button className="sbtn danger solid" onClick={runConfirm}>Confirm</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}