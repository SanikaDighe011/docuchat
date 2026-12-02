import json

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

import models
from auth import get_current_user
from chat_service import answer_question
from database import get_db
from gemini_client import GeminiError
from schemas_chat import ChatRequest, ChatResponse, ConversationDetail, ConversationOut

router = APIRouter(prefix="/api/chat", tags=["Chat"])


def own_conversation(db: Session, user: models.User, conversation_id: int) -> models.Conversation:
    conv = (
        db.query(models.Conversation)
        .filter(models.Conversation.id == conversation_id, models.Conversation.user_id == user.id)
        .first()
    )
    if conv is None:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return conv


def parse_payload(raw):
    """Older messages stored a plain list of sources; newer ones store sources and data."""
    if not raw:
        return [], None
    try:
        obj = json.loads(raw)
    except ValueError:
        return [], None
    if isinstance(obj, list):
        return obj, None
    return obj.get("sources", []), obj.get("data")


def msg_out(m: models.Message) -> dict:
    sources, data = parse_payload(m.sources_json)
    return {
        "id": m.id,
        "role": m.role,
        "content": m.content,
        "sources": sources,
        "data": data,
        "created_at": m.created_at,
    }


@router.post("", response_model=ChatResponse)
def chat(
    req: ChatRequest,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    conv = own_conversation(db, user, req.conversation_id) if req.conversation_id else None
    history = list(conv.messages) if conv else []

    if req.regenerate:
        last_user = next((m for m in reversed(history) if m.role == "user"), None)
        if conv is None or last_user is None:
            raise HTTPException(status_code=400, detail="There is no question to answer again.")
        question = last_user.content
        history = [m for m in history if m.id < last_user.id]
    else:
        question = req.message.strip()
        if not question:
            raise HTTPException(status_code=400, detail="Please type a question.")

    # 1. Compute the answer first. Nothing is saved if this fails.
    try:
        answer, sources, data = answer_question(db, user.id, question, history, req.document_ids)
    except GeminiError as e:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(e))

    # 2. Save everything.
    user_msg = None
    if req.regenerate:
        for m in list(conv.messages):
            if m.id > last_user.id:
                db.delete(m)
    else:
        if conv is None:
            title = question if len(question) <= 60 else question[:60] + "..."
            conv = models.Conversation(user_id=user.id, title=title)
            db.add(conv)
            db.commit()
            db.refresh(conv)
        user_msg = models.Message(conversation_id=conv.id, role="user", content=question)
        db.add(user_msg)

    payload = json.dumps({"sources": sources, "data": data}) if (sources or data) else None
    assistant_msg = models.Message(
        conversation_id=conv.id,
        role="assistant",
        content=answer,
        sources_json=payload,
    )
    db.add(assistant_msg)
    db.commit()
    if user_msg:
        db.refresh(user_msg)
    db.refresh(assistant_msg)

    return {
        "conversation": conv,
        "user_message": msg_out(user_msg) if user_msg else None,
        "assistant_message": msg_out(assistant_msg),
    }


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    return (
        db.query(models.Conversation)
        .filter(models.Conversation.user_id == user.id)
        .order_by(models.Conversation.id.desc())
        .all()
    )


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    conv = own_conversation(db, user, conversation_id)
    return {"conversation": conv, "messages": [msg_out(m) for m in conv.messages]}


@router.post("/conversations/{conversation_id}/clear", status_code=status.HTTP_204_NO_CONTENT)
def clear_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    conv = own_conversation(db, user, conversation_id)
    for m in list(conv.messages):
        db.delete(m)
    db.commit()


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    conv = own_conversation(db, user, conversation_id)
    db.delete(conv)
    db.commit()