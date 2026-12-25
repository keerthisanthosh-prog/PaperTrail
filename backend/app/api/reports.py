"""Report generation and Markdown/PDF export endpoints."""

import re
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import FileResponse, Response

from app.config import get_settings
from app.models.report import ReportRequest, ReportResponse
from app.repositories import store
from app.services.comparison import AnalysisPreconditionError
from app.services.report_gen import _render_pdf_from_markdown, generate_report

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.post("", response_model=ReportResponse)
async def create_report(req: ReportRequest) -> ReportResponse:
    """Generate and persist a structured academic report (Markdown + PDF)."""
    try:
        return generate_report(req)
    except AnalysisPreconditionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("", response_model=list[ReportResponse])
async def list_saved_reports() -> list[ReportResponse]:
    """List generated reports."""
    return store.list_reports()


@router.get("/{report_id}/download")
async def download_report(
    report_id: str,
    format: str = Query(default="pdf", pattern="^(pdf|markdown)$"),
) -> Response:
    """Download a generated report in PDF or Markdown format."""
    found = store.get_report(report_id)
    if not found:
        raise HTTPException(status_code=404, detail="Report not found.")
    report, pdf_path = found
    safe_slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", report.title).strip("_") or "papertrail_report"

    if format == "markdown":
        return Response(
            content=report.markdown_content,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{safe_slug}.md"'},
        )

    pdf_file = Path(pdf_path) if pdf_path else None
    if not pdf_file or not pdf_file.exists():
        reports_dir = get_settings().resolved_reports_dir
        candidate = reports_dir / (pdf_file.name if pdf_file else f"papertrail_report_{report_id}.pdf")
        if not candidate.exists():
            candidate = reports_dir / f"papertrail_report_{report_id}.pdf"
        if not candidate.exists():
            _render_pdf_from_markdown(report.markdown_content, candidate, report.title)
        pdf_file = candidate

    return FileResponse(
        path=str(pdf_file),
        media_type="application/pdf",
        filename=f"{safe_slug}.pdf",
    )
