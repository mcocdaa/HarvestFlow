# @file backend/api/v1/curator.py
# @brief Curator API routes with AppContainer dependency injection

from fastapi import APIRouter, Depends, HTTPException

from api.v1.common import bad_request, not_found, ok
from core.constants import MAX_SCORE, MIN_SCORE
from core.dependencies import get_curator_manager
from managers.curator_manager import CuratorManager

router = APIRouter()


@router.post("/curator/evaluate/{session_id}")
def evaluate_session(
    session_id: str,
    curator: CuratorManager = Depends(get_curator_manager),
) -> dict:
    result = curator.evaluate_session(session_id)
    if not result:
        raise not_found("Session not found")
    error = result.get("error")
    if error:
        if error == "session not found":
            raise not_found(error)
        if "not in raw" in error or "disabled" in error:
            raise HTTPException(409, detail=error)
        raise bad_request(error)
    return ok(**result)


@router.post("/curator/evaluate-all")
def evaluate_all(
    curator: CuratorManager = Depends(get_curator_manager),
) -> dict:
    return curator.evaluate_all()


@router.get("/curator/status")
def get_curator_status(
    curator: CuratorManager = Depends(get_curator_manager),
) -> dict:
    return {
        "enabled": curator.enabled,
        "auto_approve_threshold": curator.auto_approve_threshold,
        "score_min": MIN_SCORE,
        "score_max": MAX_SCORE,
    }
