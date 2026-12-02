from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator

from schemas_docs import DocumentOut


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)

    @field_validator("full_name")
    @classmethod
    def clean_name(cls, v):
        v = " ".join(v.split())
        if len(v) < 2:
            raise ValueError("Please enter your full name.")
        return v


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8)
    confirm_password: str

    @field_validator("new_password")
    @classmethod
    def strong_password(cls, v):
        if len(v.encode("utf-8")) > 72:
            raise ValueError("Password is too long (maximum 72 bytes).")
        if not any(c.isalpha() for c in v):
            raise ValueError("Password must contain at least one letter.")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one number.")
        return v

    @model_validator(mode="after")
    def check(self):
        if self.new_password != self.confirm_password:
            raise ValueError("Passwords do not match.")
        if self.new_password == self.current_password:
            raise ValueError("The new password must be different from the current one.")
        return self


class ConversationSummary(BaseModel):
    id: int
    title: str
    created_at: datetime
    message_count: int


class DashboardOut(BaseModel):
    total_documents: int
    completed: int
    processing: int
    failed: int
    questions_asked: int
    storage_bytes: int
    recent_documents: list[DocumentOut]
    recent_conversations: list[ConversationSummary]