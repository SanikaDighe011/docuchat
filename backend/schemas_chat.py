from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ChatRequest(BaseModel):
    message: str = Field(default="", max_length=4000)
    conversation_id: int | None = None
    document_ids: list[int] | None = None     # None = all ready documents
    regenerate: bool = False                  # redo the last answer


class SourceOut(BaseModel):
    n: int
    document_id: int
    filename: str
    page: int
    snippet: str


class MessageOut(BaseModel):
    id: int
    role: str
    content: str
    sources: list[SourceOut] = []
    created_at: datetime


class ConversationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    created_at: datetime


class ChatResponse(BaseModel):
    conversation: ConversationOut
    user_message: MessageOut | None
    assistant_message: MessageOut


class ConversationDetail(BaseModel):
    conversation: ConversationOut
    messages: list[MessageOut]