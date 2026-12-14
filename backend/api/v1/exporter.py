# @file backend/api/v1/exporter.py
# @brief Exporter API routes with AppContainer dependency injection

from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from api.v1.common import bad_request, not_found
from core.constants import ExportFormat, MAX_SCORE, MIN_SCORE
from core.dependencies import get_exporter_manager
from managers.exporter_manager import ExporterManager


class ExportRequest(BaseModel):
    format: Optional[str] = None
    min_score: Optional[int] = Field(default=None, ge=MIN_SCORE, le=MAX_SCORE)
    agent_role: Optional[str] = None
    task_type: Optional[str] = None
    tags: Optional[List[str]] = None
    version: Optional[str] = "v1"


class ZipDownloadRequest(BaseModel):
    filenames: List[str]


router = APIRouter()


@router.post("/exporter/export")
def export_sessions(
    request: ExportRequest,
    exporter: ExporterManager = Depends(get_exporter_manager),
) -> dict:
    result = exporter.export(
        format=request.format,
        min_score=request.min_score,
        agent_role=request.agent_role,
        task_type=request.task_type,
        tags=request.tags,
        version=request.version or "v1",
    )
    if not result.get("success"):
        raise HTTPException(400, detail=result.get("message", "Export failed"))
    return result


@router.get("/exporter/history")
def get_export_history(
    limit: int = 20,
    exporter: ExporterManager = Depends(get_exporter_manager),
) -> dict:
    records = exporter.get_export_history(limit)
    return {"exports": records}


@router.get("/exporter/formats")
def get_supported_formats(all: bool = False) -> dict:
    if all:
        return {"formats": [f.value for f in ExportFormat]}
    return {"formats": ["sharegpt", "alpaca"]}


@router.get("/exporter/download")
def download_export(
    filename: str,
    exporter: ExporterManager = Depends(get_exporter_manager),
):
    """Download a single exported .jsonl file inside the configured export directory."""
    try:
        file_path = exporter.resolve_export_file(filename)
    except ValueError:
        raise bad_request("Invalid filename")
    except FileNotFoundError:
        raise not_found("Export file not found")
    return FileResponse(file_path, media_type="application/x-ndjson", filename=filename)


@router.post("/exporter/download-zip")
def download_export_zip(
    request: ZipDownloadRequest,
    exporter: ExporterManager = Depends(get_exporter_manager),
) -> Response:
    """Bundle multiple exported .jsonl files into an in-memory ZIP archive."""
    try:
        data = exporter.build_export_zip(request.filenames)
    except ValueError:
        raise bad_request("No valid files to download")
    except FileNotFoundError as exc:
        raise not_found(f"Export file not found: {exc}")

    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"harvestflow-exports-{timestamp}.zip"
    return Response(
        content=data,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
