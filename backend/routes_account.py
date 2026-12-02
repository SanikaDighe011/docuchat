from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

import models
from auth import get_current_user, hash_password, verify_password
from database import get_db
from rate_limit import AttemptLimiter
from schemas import UserOut
from schemas_account import DashboardOut, PasswordChange, ProfileUpdate

router = APIRouter(prefix="/api", tags=["Account"])
password_attempts = AttemptLimiter(5, 15 * 60, "Too many incorrect passwords.")


@router.get("/dashboard", response_model=DashboardOut)
def dashboard(
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    status_rows = (
        db.query(models.Document.status, func.count(models.Document.id))
        .filter(models.Document.user_id == user.id)
        .group_by(models.Document.status)
        .all()
    )
    counts = dict(status_rows)

    storage = (
        db.query(func.coalesce(func.sum(models.Document.size_bytes), 0))
        .filter(models.Document.user_id == user.id)
        .scalar()
    )

    questions = (
        db.query(func.count(models.Message.id))
        .join(models.Conversation, models.Message.conversation_id == models.Conversation.id)
        .filter(models.Conversation.user_id == user.id, models.Message.role == "user")
        .scalar()
    )

    recent_docs = (
        db.query(models.Document)
        .filter(models.Document.user_id == user.id)
        .order_by(models.Document.id.desc())
        .limit(5)
        .all()
    )

    recent_convs = (
        db.query(models.Conversation)
        .filter(models.Conversation.user_id == user.id)
        .order_by(models.Conversation.id.desc())
        .limit(5)
        .all()
    )

    return {
        "total_documents": sum(counts.values()),
        "completed": counts.get("completed", 0),
        "processing": counts.get("uploaded", 0) + counts.get("processing", 0),
        "failed": counts.get("failed", 0),
        "questions_asked": questions or 0,
        "storage_bytes": int(storage or 0),
        "recent_documents": recent_docs,
        "recent_conversations": [
            {
                "id": c.id,
                "title": c.title,
                "created_at": c.created_at,
                "message_count": len(c.messages),
            }
            for c in recent_convs
        ],
    }


@router.get("/account/usage")
def usage(
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    rows = (
        db.query(
            models.Document.file_type,
            func.count(models.Document.id),
            func.coalesce(func.sum(models.Document.size_bytes), 0),
        )
        .filter(models.Document.user_id == user.id)
        .group_by(models.Document.file_type)
        .all()
    )
    by_type = [
        {"file_type": t, "count": int(c), "bytes": int(b)}
        for t, c, b in sorted(rows, key=lambda r: -int(r[2]))
    ]
    return {
        "total_documents": sum(r["count"] for r in by_type),
        "total_bytes": sum(r["bytes"] for r in by_type),
        "by_type": by_type,
    }


@router.patch("/account/profile", response_model=UserOut)
def update_profile(
    data: ProfileUpdate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    user.full_name = data.full_name
    db.commit()
    db.refresh(user)
    return user


@router.post("/account/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    data: PasswordChange,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    password_attempts.check(user.id)
    if not verify_password(data.current_password, user.password_hash):
        password_attempts.record(user.id)
        raise HTTPException(status_code=400, detail="Your current password is incorrect.")
    password_attempts.reset(user.id)

    user.password_hash = hash_password(data.new_password)
    user.token_version = (user.token_version or 0) + 1   # every existing login token stops working
    db.commit()