# @file backend/api/v1/session.py
# @brief Session API routes with AppContainer dependency injection and typed status/score schema

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field

from api.v1.common import not_found, ok
from core.constants import MAX_SCORE, MIN_SCORE, SessionStatus
from core.dependencies import get_session_manager
from managers.session_manager import SessionManager


class SessionUpdate(BaseModel):
    status: Optional[SessionStatus] = None
    quality_auto_score: Optional[int] = Field(default=None, ge=MIN_SCORE, le=MAX_SCORE)
    quality_manual_score: Optional[int] = Field(default=None, ge=MIN_SCORE, le=MAX_SCORE)
    agent_role: Optional[str] = None
    task_type: Optional[str] = None
    tools_used: Optional[List[str]] = None
    tags: Optional[List[str]] = None


router = APIRouter()


@router.get("/sessions/{session_id}")
def get_session(
    session_id: str,
    sessions: SessionManager = Depends(get_session_manager),
) -> dict:
    session = sessions.get_session(session_id)
    if not session:
        raise not_found("Session not found")
    return ok(session=session)


@router.get("/sessions/{session_id}/content")
def get_session_content(
    session_id: str,
    sessions: SessionManager = Depends(get_session_manager),
) -> dict:
    content = sessions.get_session_content(session_id)
    if not content:
        raise not_found("Content not found")
    return ok(content=content)


@router.get("/sessions")
def get_sessions(
    status: Optional[SessionStatus] = None,
    page: int = 1,
    page_size: int = 20,
    sort: str = "recent",
    cursor: Optional[str] = None,
    sessions: SessionManager = Depends(get_session_manager),
) -> dict:
    return sessions.get_sessions(
        status=status.value if status is not None else None,
        page=page,
        page_size=page_size,
        sort=sort,
        cursor=cursor,
    )


@router.patch("/sessions/{session_id}")
def update_session(
    session_id: str,
    updates: SessionUpdate,
    sessions: SessionManager = Depends(get_session_manager),
) -> dict:
    try:
        result = sessions.update_session(
            session_id,
            updates.model_dump(exclude_none=True),
            operator="user",
        )
    except ValueError:
        raise HTTPException(409, detail="Invalid status transition")
    if result is None:
        raise not_found("Session not found")
    return ok(session=result)


@router.delete("/sessions/{session_id}")
def delete_session(
    session_id: str,
    sessions: SessionManager = Depends(get_session_manager),
):
    success = sessions.delete_session(session_id)
    if not success:
        raise not_found("Session not found")
    return Response(status_code=204)


@router.get("/stats")
def get_stats(
    sessions: SessionManager = Depends(get_session_manager),
) -> dict:
    return sessions.get_stats()
