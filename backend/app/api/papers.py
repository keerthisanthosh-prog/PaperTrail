"""Paper upload, library listing, detail, retry, and deletion endpoints."""

import asyncio
import logging
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Query, UploadFile

from app.config import get_settings
from app.models.paper import PaperDetail, PaperPage, PaperStatus, PaperSummary, UploadResponse
from app.repositories import store
from app.services.pdf_extractor import compute_file_hash, validate_pdf_bytes
from app.services.pipeline import run_paper_pipeline

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/papers", tags=["papers"])


@router.post("/upload", response_model=UploadResponse)
async def upload_papers(
    background_tasks: BackgroundTasks,
    files: list[UploadFile] = File(...),
) -> UploadResponse:
    """Upload one or more PDF research papers and queue background analysis."""
    settings = get_settings()
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    uploaded: list[PaperSummary] = []
    errors: list[dict[str, str]] = []

    for file in files:
        orig_name = Path(file.filename or "untitled.pdf").name
        if not orig_name.lower().endswith(".pdf"):
            errors.append({"filename": orig_name, "error": "Only PDF files (.pdf) are supported."})
            continue

        content = await file.read()
        if not content:
            errors.append({"filename": orig_name, "error": "Uploaded file is empty."})
            continue
        if len(content) > max_bytes:
            errors.append(
                {"filename": orig_name, "error": f"File exceeds maximum size of {settings.max_upload_size_mb} MB."}
            )
            continue
        if not validate_pdf_bytes(content[:1024]):
            errors.append({"filename": orig_name, "error": "Invalid PDF file: missing %PDF- header."})
            continue

        paper_id = str(uuid.uuid4())
        safe_dest = settings.resolved_upload_dir / f"{paper_id}.pdf"
        safe_dest.parent.mkdir(parents=True, exist_ok=True)
        safe_dest.write_bytes(content)

        file_hash = compute_file_hash(safe_dest)
        initial_title = Path(orig_name).stem.replace("_", " ").replace("-", " ").strip() or "Untitled Paper"

        paper = store.create_paper(
            paper_id=paper_id,
            title=initial_title,
            filename=orig_name,
            file_path=str(safe_dest),
            file_hash=file_hash,
            file_size_bytes=len(content),
        )
        store.create_or_get_latest_job(paper_id)
        background_tasks.add_task(run_paper_pipeline, paper_id)
        uploaded.append(paper)

    if not uploaded and errors:
        raise HTTPException(status_code=400, detail=errors[0]["error"])

    return UploadResponse(papers=uploaded, errors=errors)


@router.get("", response_model=list[PaperSummary])
async def list_library_papers(search: str = Query(default="")) -> list[PaperSummary]:
    """List uploaded papers, optionally filtered by title or filename."""
    return store.list_papers(search=search)


@router.get("/{paper_id}", response_model=PaperDetail)
async def get_paper_detail(paper_id: str) -> PaperDetail:
    """Get paper metadata and latest processing job status."""
    paper = store.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    return paper


@router.get("/{paper_id}/pages", response_model=list[PaperPage])
async def get_paper_extracted_pages(paper_id: str) -> list[PaperPage]:
    """Return extracted page-by-page text for evidence inspection."""
    paper = store.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    return store.get_paper_pages(paper_id)


@router.post("/{paper_id}/retry", response_model=PaperDetail)
async def retry_paper_processing(paper_id: str, background_tasks: BackgroundTasks) -> PaperDetail:
    """Retry processing for a failed or incomplete paper, preserving completed stages."""
    paper = store.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    if paper.status in {PaperStatus.EXTRACTING, PaperStatus.ANALYSING}:
        raise HTTPException(status_code=409, detail="Paper is already processing.")

    store.update_paper_status(
        paper_id,
        status=PaperStatus.UPLOADED,
        processing_stage="Retrying",
        error_message="",
    )
    background_tasks.add_task(run_paper_pipeline, paper_id)
    refreshed = store.get_paper(paper_id)
    assert refreshed is not None
    return refreshed


@router.delete("/{paper_id}")
async def delete_library_paper(paper_id: str) -> dict[str, str]:
    """Delete a paper, its stored PDF file, and all associated analysis records."""
    file_path = store.delete_paper(paper_id)
    if file_path is None:
        raise HTTPException(status_code=404, detail="Paper not found.")
    try:
        p = Path(file_path)
        if p.exists():
            p.unlink()
    except OSError as exc:
        logger.warning("Could not delete PDF file %s: %s", file_path, exc)
    return {"status": "deleted", "paper_id": paper_id}
