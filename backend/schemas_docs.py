from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    file_type: str
    size_bytes: int
    page_count: int
    status: str
    stage: str
    error_message: str | None
    used_ocr: bool
    created_at: datetime


class RejectedFile(BaseModel):
    filename: str
    reason: str


class UploadResponse(BaseModel):
    documents: list[DocumentOut]
    rejected: list[RejectedFile]