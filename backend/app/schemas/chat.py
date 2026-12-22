"""Pydantic schemas for AI Healthcare Assistant chat sessions and messages."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import ChatRole


class PendingAction(BaseModel):
    tool_name: str
    summary: str
    arguments: dict[str, Any]


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=1500)
    session_token: str | None = Field(default=None, max_length=64)
    confirm_action: bool = False
    pending_action: PendingAction | None = None


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: ChatRole
    content: str
    tool_name: str | None = None
    tool_payload: dict[str, Any] | None = None
    created_at: datetime


class ChatSessionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    session_token: str
    title: str
    provider: str
    created_at: datetime
    updated_at: datetime


class ChatSessionDetail(ChatSessionSummary):
    messages: list[ChatMessageOut] = Field(default_factory=list)


class ChatResponse(BaseModel):
    session_token: str
    reply: str
    tool_used: str | None = None
    tool_result: dict[str, Any] | None = None
    requires_confirmation: bool = False
    pending_action: PendingAction | None = None
    provider: str
    disclaimer: str
