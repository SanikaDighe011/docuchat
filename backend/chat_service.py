import re

import models
import vector_store
from gemini_client import GeminiError, generate
from table_engine import TABLE_TYPES, CannotAnswer, answer_from_tables, load_table

NOT_FOUND = "I couldn't find that in your documents."

DATA_WORDS = [
    "how many", "average", "mean", "count", "percentage", "percent", "total", "sum",
    "chart", "plot", "graph", "top ", "highest", "lowest", "maximum", "minimum",
    "median", "rate", "missing", "distribution",
]


def ready_documents(db, user_id, requested):
    """This user's completed documents, optionally limited to the chosen ones."""
    query = db.query(models.Document).filter(
        models.Document.user_id == user_id,
        models.Document.status == "completed",
    )
    if requested:
        query = query.filter(models.Document.id.in_(requested))
    docs = query.all()
    text_docs = [d for d in docs if d.file_type not in TABLE_TYPES]
    table_docs = [d for d in docs if d.file_type in TABLE_TYPES]
    return text_docs, table_docs


def make_standalone(question, history):
    """Chat memory: turn a follow-up like 'and the price?' into a full question."""
    if not history:
        return question

    lines = []
    for m in history[-6:]:                              # last 3 question/answer pairs
        who = "User" if m.role == "user" else "Assistant"
        lines.append(f"{who}: {m.content[:300]}")

    prompt = f"""Here is a conversation, followed by a new message from the user.
Rewrite the new message as one complete, standalone question that can be understood
without the conversation. If it is already standalone, return it unchanged.
Return ONLY the question, nothing else.

Conversation:
{chr(10).join(lines)}

New message: {question}"""

    try:
        out = generate(prompt, rounds=1, max_seconds=25).strip().strip('"')
        return out or question
    except Exception:
        return question                                 # fall back to the original


def wants_data(question, table_docs):
    """Used only when the selection has both text documents and tables."""
    names = ", ".join(d.filename for d in table_docs)
    prompt = f"""Decide where to look to answer the question.
Reply with exactly one word: DATA or DOCS.
DATA = counts, totals, averages, percentages, rankings, charts, missing values or other calculations on these table files: {names}
DOCS = definitions, explanations, summaries or facts from the text documents.

Question: {question}"""
    try:
        return "DATA" in generate(prompt, rounds=1, max_seconds=20).upper()
    except GeminiError:
        q = question.lower()
        return any(w in q for w in DATA_WORDS)


def retrieve(user_id, doc_ids, question, k=5):
    collection = vector_store.user_collection(user_id)
    if collection.count() == 0 or not doc_ids:
        return []

    embedding = vector_store.get_embedder().encode([question]).tolist()
    result = collection.query(
        query_embeddings=embedding,
        n_results=min(k, collection.count()),
        where={"document_id": {"$in": doc_ids}},
    )

    sources = []
    for i, (text, meta) in enumerate(zip(result["documents"][0], result["metadatas"][0])):
        sources.append({
            "n": i + 1,
            "document_id": meta["document_id"],
            "filename": meta["filename"],
            "page": meta["page"],
            "snippet": text[:300],
            "kind": "text",
            "text": text,
        })
    return sources


def build_prompt(question, sources):
    blocks = "\n\n".join(
        f"[{s['n']}] (file: {s['filename']}, page {s['page']})\n{s['text']}" for s in sources
    )
    return f"""You answer questions using ONLY the numbered sources below.

Rules:
- Use only facts found in the sources. Do not use outside knowledge.
- After each claim, cite the sources you used with their numbers in square brackets, like [1] or [2][3].
- If the sources do not contain the answer, reply with exactly: {NOT_FOUND}
- Write clear, concise Markdown.

Sources:
{blocks}

Question: {question}"""


def pick_cited(answer, sources):
    """Show the sources the answer cites. They always come from the database."""
    if NOT_FOUND.lower() in answer.lower():
        return []
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
    chosen = [s for s in sources if s["n"] in cited]
    return chosen or sources          # no markers: show what the answer was built from


def answer_question(db, user_id, question, history, requested_ids):
    """Returns (answer_text, sources_to_save, data_or_None)."""
    text_docs, table_docs = ready_documents(db, user_id, requested_ids)

    if not text_docs and not table_docs:
        if requested_ids:
            return "The selected documents are not ready for questions yet.", [], None
        return "You have no documents ready for questions yet. Upload a document first.", [], None

    standalone = make_standalone(question, history)

    # Which path? Tables only -> data. Text only -> documents. Both -> ask.
    if table_docs and not text_docs:
        use_data = True
    elif table_docs and text_docs:
        use_data = wants_data(standalone, table_docs)
    else:
        use_data = False

    if use_data:
        try:
            tables = [(d, load_table(user_id, d)) for d in table_docs]
            result = answer_from_tables(standalone, tables)
            return result["answer"], [result["source"]], result["data"]
        except CannotAnswer as e:
            if not text_docs:
                return str(e), [], None
            # otherwise fall through and try the text documents

    doc_ids = [d.id for d in text_docs]
    sources = retrieve(user_id, doc_ids, standalone)
    if not sources:
        return NOT_FOUND, [], None

    answer = generate(build_prompt(standalone, sources)).strip()
    cited = pick_cited(answer, sources)
    for s in cited:
        s.pop("text", None)                             # store only the short snippet
    return answer, cited, None