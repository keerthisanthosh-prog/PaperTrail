"""Methodology profile and reproducibility audit endpoints."""

from fastapi import APIRouter, HTTPException

from app.models.analysis import MethodologyProfileResponse, ReproducibilityAuditResponse
from app.models.paper import PaperStatus
from app.repositories import store

router = APIRouter(prefix="/api/papers", tags=["analysis"])


@router.get("/{paper_id}/profile", response_model=MethodologyProfileResponse)
async def get_paper_profile(paper_id: str) -> MethodologyProfileResponse:
    """Return the extracted methodology profile and evidence passages for a completed paper."""
    paper = store.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    if paper.status != PaperStatus.COMPLETED:
        raise HTTPException(
            status_code=409,
            detail=f"Paper analysis is not completed (current status: {paper.status.value}).",
        )
    profile = store.get_methodology_profile(paper_id)
    if not profile:
        raise HTTPException(status_code=404, detail="Methodology profile not found.")
    return profile


@router.get("/{paper_id}/reproducibility", response_model=ReproducibilityAuditResponse)
async def get_paper_reproducibility(paper_id: str) -> ReproducibilityAuditResponse:
    """Return the reproducibility documentation audit for a completed paper."""
    paper = store.get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found.")
    if paper.status != PaperStatus.COMPLETED:
        raise HTTPException(
            status_code=409,
            detail=f"Paper analysis is not completed (current status: {paper.status.value}).",
        )
    audit = store.get_reproducibility_audit(paper_id)
    if not audit:
        raise HTTPException(status_code=404, detail="Reproducibility audit not found.")
    return audit
