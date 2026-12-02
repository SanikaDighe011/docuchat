import re

import models
import vector_store
from gemini_client import generate

NOT_FOUND = "I couldn't find that in your documents."


def ready_document_ids(db, user_id, requested):
    """Only this user's completed documents, optionally limited to the chosen ones."""
    query = db.query(models.Document).filter(
        models.Document.user_id == user_id,
        models.Document.status == "completed",
    )
    if requested:
        query = query.filter(models.Document.id.in_(requested))
    return [d.id for d in query.all()]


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
    """Returns (answer_text, sources_to_save)."""
    doc_ids = ready_document_ids(db, user_id, requested_ids)
    if not doc_ids:
        if requested_ids:
            return "The selected documents are not ready for questions yet.", []
        return "You have no documents ready for questions yet. Upload a document first.", []

    standalone = make_standalone(question, history)
    sources = retrieve(user_id, doc_ids, standalone)
    if not sources:
        return NOT_FOUND, []

    answer = generate(build_prompt(standalone, sources)).strip()
    cited = pick_cited(answer, sources)
    for s in cited:
        s.pop("text", None)                             # store only the short snippet
    return answer, cited