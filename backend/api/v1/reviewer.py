# @file backend/api/v1/reviewer.py
# @brief Reviewer API routes with AppContainer dependency injection and 1-5 score validation

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, Query
from pydantic import BaseModel, Field

from api.v1.common import not_found, ok, raise_from_result
from core.constants import MAX_SCORE, MIN_SCORE
from core.dependencies import get_reviewer_manager
from managers.reviewer_manager import ReviewerManager

router = APIRouter()


class ReviewPayload(BaseModel):
    notes: Optional[str] = None
    score: Optional[int] = Field(default=None, ge=MIN_SCORE, le=MAX_SCORE)
    extras: Dict[str, Any] = Field(default_factory=dict)


def _review_ok(result: dict) -> dict:
    if result.get("error") == "session not found":
        raise not_found(result["error"])
    return ok(session=raise_from_result(result, "Session not found"))


@router.get("/reviewer/pending")
def get_pending_sessions(
    page: int = 1,
    page_size: int = 20,
    reviewer: ReviewerManager = Depends(get_reviewer_manager),
) -> dict:
    return reviewer.get_pending_sessions(page, page_size)


@router.get("/reviewer/extra-fields")
def get_extra_fields(
    reviewer: ReviewerManager = Depends(get_reviewer_manager),
) -> dict:
    return {"fields": reviewer.get_extra_fields()}


@router.post("/reviewer/approve/{session_id}")
def approve_session(
    session_id: str,
    notes: Optional[str] = None,
    score: Optional[int] = Query(default=None, ge=MIN_SCORE, le=MAX_SCORE),
    payload: Optional[ReviewPayload] = Body(default=None),
    reviewer: ReviewerManager = Depends(get_reviewer_manager),
) -> dict:
    resolved_notes = notes if notes is not None else (payload.notes if payload else None)
    resolved_score = score if score is not None else (payload.score if payload else None)
    extras = payload.extras if (payload and payload.extras) else None
    return _review_ok(reviewer.approve_session(session_id, resolved_notes, resolved_score, extras))


@router.post("/reviewer/reject/{session_id}")
def reject_session(
    session_id: str,
    notes: Optional[str] = None,
    score: Optional[int] = Query(default=None, ge=MIN_SCORE, le=MAX_SCORE),
    payload: Optional[ReviewPayload] = Body(default=None),
    reviewer: ReviewerManager = Depends(get_reviewer_manager),
) -> dict:
    resolved_notes = notes if notes is not None else (payload.notes if payload else None)
    resolved_score = score if score is not None else (payload.score if payload else None)
    extras = payload.extras if (payload and payload.extras) else None
    return _review_ok(reviewer.reject_session(session_id, resolved_notes, resolved_score, extras))


@router.post("/reviewer/batch-approve")
def batch_approve(
    session_ids: List[str],
    reviewer: ReviewerManager = Depends(get_reviewer_manager),
) -> dict:
    return reviewer.batch_approve(session_ids)


@router.post("/reviewer/batch-reject")
def batch_reject(
    session_ids: List[str],
    reviewer: ReviewerManager = Depends(get_reviewer_manager),
) -> dict:
    return reviewer.batch_reject(session_ids)


@router.get("/reviewer/audit-logs")
def get_audit_logs(
    session_id: Optional[str] = None,
    reviewer: ReviewerManager = Depends(get_reviewer_manager),
) -> dict:
    logs = reviewer.get_audit_logs(session_id)
    return {"logs": logs}
