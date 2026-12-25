"""Cross-paper comparison endpoints."""

from fastapi import APIRouter, HTTPException

from app.models.comparison import ComparisonRequest, ComparisonResponse
from app.repositories import store
from app.services.ai_provider import AIProviderError
from app.services.comparison import AnalysisPreconditionError, compare_papers

router = APIRouter(prefix="/api/comparisons", tags=["comparisons"])


@router.post("", response_model=ComparisonResponse)
async def create_comparison(req: ComparisonRequest) -> ComparisonResponse:
    """Compare two or more analysed papers and evaluate experimental comparability."""
    try:
        return await compare_papers(req.paper_ids)
    except AnalysisPreconditionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("", response_model=list[ComparisonResponse])
async def list_saved_comparisons() -> list[ComparisonResponse]:
    """List saved cross-paper comparisons."""
    return store.list_comparisons()


@router.get("/{comparison_id}", response_model=ComparisonResponse)
async def get_saved_comparison(comparison_id: str) -> ComparisonResponse:
    """Retrieve a saved cross-paper comparison by ID."""
    comp = store.get_comparison(comparison_id)
    if not comp:
        raise HTTPException(status_code=404, detail="Comparison not found.")
    return comp
