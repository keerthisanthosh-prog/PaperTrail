"""Pydantic models for academic report generation and export."""

from enum import Enum
from pydantic import BaseModel, Field


class ReportType(str, Enum):
    SINGLE_PAPER = "single_paper"
    CROSS_PAPER = "cross_paper"
    FULL_PORTFOLIO = "full_portfolio"


class ReportRequest(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    paper_ids: list[str] = Field(..., min_length=1)
    comparison_id: str | None = None
    gap_analysis_id: str | None = None
    include_methodology: bool = True
    include_reproducibility: bool = True
    include_evidence: bool = True


class ReportResponse(BaseModel):
    id: str
    title: str
    report_type: ReportType
    paper_ids: list[str]
    comparison_id: str | None = None
    gap_analysis_id: str | None = None
    markdown_content: str
    has_pdf: bool = True
    created_at: str
