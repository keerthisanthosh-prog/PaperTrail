"""Cross-paper research gap discovery endpoints."""

from fastapi import APIRouter, HTTPException

from app.models.gaps import GapRequest, ResearchGapResponse
from app.repositories import store
from app.services.ai_provider import AIProviderError
from app.services.comparison import AnalysisPreconditionError
from app.services.gaps import analyse_research_gaps

router = APIRouter(prefix="/api/gaps", tags=["gaps"])


@router.post("", response_model=ResearchGapResponse)
async def create_gap_analysis(req: GapRequest) -> ResearchGapResponse:
    """Discover cross-paper research gaps and opportunities across 2+ analysed papers."""
    try:
        return await analyse_research_gaps(req.paper_ids)
    except AnalysisPreconditionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("", response_model=list[ResearchGapResponse])
async def list_saved_gap_analyses() -> list[ResearchGapResponse]:
    """List saved research gap analyses."""
    return store.list_gap_analyses()


@router.get("/{gap_id}", response_model=ResearchGapResponse)
async def get_saved_gap_analysis(gap_id: str) -> ResearchGapResponse:
    """Retrieve a saved research gap analysis by ID."""
    gap = store.get_gap_analysis(gap_id)
    if not gap:
        raise HTTPException(status_code=404, detail="Research gap analysis not found.")
    return gap
