"""AI Healthcare Assistant REST endpoints."""

import asyncio
from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, oauth2_scheme
from app.database.session import get_db
from app.models import User
from app.schemas.chat import (
    ChatMessageRequest,
    ChatResponse,
    ChatSessionDetail,
    ChatSessionSummary,
)
from app.services.chat_service import (
    get_user_chat_session,
    handle_chat_message,
    list_user_chat_sessions,
)
from app.services.mcp_client import invoke_mcp_tool

router = APIRouter(prefix="/chat", tags=["AI Assistant"])


@router.post(
    "/message",
    response_model=ChatResponse,
    summary="Send a natural language message to the authenticated AI assistant (MCP-backed)",
)
def send_message(
    payload: ChatMessageRequest,
    db: Session = Depends(get_db),
    token: str = Depends(oauth2_scheme),
    current_user: User = Depends(get_current_user),
) -> ChatResponse:
    def _mcp_executor(
        _db: Session,
        _user: User,
        tool_name: str,
        arguments: dict[str, Any],
    ) -> dict[str, Any]:
        args = dict(arguments)
        # Only reach executor for write tools after explicit user confirmation
        if tool_name in ("book_appointment", "cancel_appointment"):
            args["confirm"] = True
        return asyncio.run(invoke_mcp_tool(tool_name, token, args))

    return handle_chat_message(db, current_user, payload, executor=_mcp_executor)


@router.get(
    "/sessions",
    response_model=list[ChatSessionSummary],
    summary="List authenticated user's conversation history",
)
def get_sessions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[ChatSessionSummary]:
    return list_user_chat_sessions(db, current_user)


@router.get(
    "/sessions/{session_token}",
    response_model=ChatSessionDetail,
    summary="Fetch messages for a specific chat session (ownership-enforced)",
)
def get_session(
    session_token: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ChatSessionDetail:
    return get_user_chat_session(db, current_user, session_token)
