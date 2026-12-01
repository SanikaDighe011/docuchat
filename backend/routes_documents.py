import os
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

import models
import vector_store
from auth import get_current_user
from database import get_db
from processing import UPLOAD_DIR, process_document
from schemas_docs import DocumentOut, RejectedFile, UploadResponse

router = APIRouter(prefix="/api/documents", tags=["Documents"])

ALLOWED_TYPES = {"pdf", "txt", "docx", "csv", "xls", "xlsx"}
MAX_BYTES = 25 * 1024 * 1024  # 25 MB


def get_own_document(db: Session, user: models.User, doc_id: int) -> models.Document:
    doc = (
        db.query(models.Document)
        .filter(models.Document.id == doc_id, models.Document.user_id == user.id)
        .first()
    )
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return doc


@router.post("/upload", response_model=UploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_documents(
    background: BackgroundTasks,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    user_dir = UPLOAD_DIR / str(user.id)
    user_dir.mkdir(parents=True, exist_ok=True)

    saved, rejected = [], []

    for f in files:
        name = os.path.basename(f.filename or "file")[:255]
        ext = Path(name).suffix.lower().lstrip(".")

        if ext not in ALLOWED_TYPES:
            rejected.append(RejectedFile(
                filename=name,
                reason="Unsupported type. Allowed: PDF, TXT, DOCX, CSV, XLS, XLSX.",
            ))
            continue

        data = await f.read()
        if not data:
            rejected.append(RejectedFile(filename=name, reason="The file is empty."))
            continue
        if len(data) > MAX_BYTES:
            rejected.append(RejectedFile(filename=name, reason="The file is larger than 25 MB."))
            continue

        stored_name = f"{uuid.uuid4().hex}.{ext}"          # never trust the user's file name on disk
        (user_dir / stored_name).write_bytes(data)

        doc = models.Document(
            user_id=user.id,
            filename=name,
            stored_name=stored_name,
            file_type=ext,
            size_bytes=len(data),
            status="uploaded",
            stage="File uploaded",
        )
        db.add(doc)
        db.commit()
        db.refresh(doc)

        background.add_task(process_document, doc.id)      # runs after the response is sent
        saved.append(doc)

    if not saved:
        reasons = " ".join(f"{r.filename}: {r.reason}" for r in rejected)
        raise HTTPException(status_code=400, detail=reasons or "No files received.")

    return {"documents": saved, "rejected": rejected}


@router.get("", response_model=list[DocumentOut])
def list_documents(
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    return (
        db.query(models.Document)
        .filter(models.Document.user_id == user.id)
        .order_by(models.Document.id.desc())
        .all()
    )


@router.get("/{doc_id}", response_model=DocumentOut)
def get_document(
    doc_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    return get_own_document(db, user, doc_id)


@router.delete("/{doc_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_document(
    doc_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    doc = get_own_document(db, user, doc_id)

    try:
        vector_store.delete_document_chunks(user.id, doc.id)
    except Exception:
        pass

    path = UPLOAD_DIR / str(user.id) / doc.stored_name
    path.unlink(missing_ok=True)
    path.with_suffix(path.suffix + ".txt").unlink(missing_ok=True)

    db.delete(doc)
    db.commit()
    
    

@router.get("/{doc_id}/text")
def get_document_text(
    doc_id: int,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    doc = get_own_document(db, user, doc_id)
    path = UPLOAD_DIR / str(user.id) / doc.stored_name
    sidecar = path.with_suffix(path.suffix + ".txt")
    if not sidecar.exists():
        raise HTTPException(status_code=404, detail="Extracted text is not available for this document.")
    text = sidecar.read_text(encoding="utf-8", errors="replace")
    limit = 300000
    return {"filename": doc.filename, "text": text[:limit], "truncated": len(text) > limit}