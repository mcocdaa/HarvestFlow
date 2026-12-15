# @file backend/api/v1/collector.py
# @brief Collector API routes with AppContainer dependency injection

from typing import Optional

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel

from api.v1.common import bad_request, ok
from core.dependencies import get_collector_manager
from managers.collector_manager import CollectorManager


class ContentImportRequest(BaseModel):
    content: str
    filename: Optional[str] = "upload.json"


router = APIRouter()


@router.post("/collector/upload")
async def upload_dataset(
    request: Request,
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    """Stream-upload multi-format trajectory datasets (OpenAI, ShareGPT, Alpaca, HarvestFlow)."""
    body = await request.body()
    content_str = body.decode("utf-8", errors="ignore")
    filename = request.headers.get("x-filename", "upload.json")
    result = collector.import_from_text(content_str, filename=filename)
    return ok(**result)


@router.post("/collector/import-content")
def import_content(
    request: ContentImportRequest,
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    """Import session text directly from a JSON payload."""
    result = collector.import_from_text(request.content, filename=request.filename or "upload.json")
    return ok(**result)


@router.get("/collector/scan")
def scan_folder(
    folder_path: Optional[str] = None,
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    files = collector.scan_folder(folder_path)
    return {"folder_path": folder_path, "files_found": len(files), "files": files}


@router.post("/collector/import")
def import_session(
    file_path: str,
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    session_id = collector.import_session(file_path)
    if not session_id:
        raise bad_request("Failed to import session")
    return ok(session_id=session_id)


@router.post("/collector/import-all")
def import_all(
    folder_path: Optional[str] = None,
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    return collector.import_all(folder_path)


@router.post("/collector/watch-folder")
def add_watch_folder(
    folder_path: str,
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    collector.add_watch_folder(folder_path)
    return ok(watch_folders=collector.watch_folders)


@router.delete("/collector/watch-folder")
def remove_watch_folder(
    folder_path: str,
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    collector.remove_watch_folder(folder_path)
    return ok(watch_folders=collector.watch_folders)


@router.get("/collector/watch-folders")
def get_watch_folders(
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    return {"watch_folders": collector.watch_folders}


@router.get("/collector/watch-state")
def get_watch_state(
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    return collector.get_watch_state()


@router.post("/collector/watch-start")
def start_watching(
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    return collector.set_watch_enabled(True)


@router.post("/collector/watch-stop")
def stop_watching(
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    return collector.set_watch_enabled(False)


@router.post("/collector/watch-run")
def watch_run_now(
    collector: CollectorManager = Depends(get_collector_manager),
) -> dict:
    return {"results": collector.watch_run_once()}
