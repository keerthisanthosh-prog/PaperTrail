"""Pydantic models for uploaded papers, pages, sections, and processing jobs."""

from enum import Enum
from pydantic import BaseModel, Field


class PaperStatus(str, Enum):
    UPLOADED = "uploaded"
    EXTRACTING = "extracting"
    ANALYSING = "analysing"
    COMPLETED = "completed"
    FAILED = "failed"


class PaperSummary(BaseModel):
    id: str
    title: str
    filename: str
    file_size_bytes: int
    page_count: int
    status: PaperStatus
    processing_stage: str = ""
    error_message: str = ""
    is_scanned: bool = False
    uploaded_at: str
    updated_at: str


class PaperPage(BaseModel):
    page_number: int
    text_content: str
    char_count: int


class PaperSection(BaseModel):
    section_index: int
    heading: str
    start_page: int
    end_page: int
    content: str


class ProcessingJob(BaseModel):
    id: str
    paper_id: str
    status: str
    current_stage: str
    completed_stages: list[str] = Field(default_factory=list)
    chunks_total: int = 0
    chunks_completed: int = 0
    ai_requests_count: int = 0
    prompt_tokens_used: int = 0
    completion_tokens_used: int = 0
    total_tokens_used: int = 0
    extraction_time_ms: int = 0
    ai_time_ms: int = 0
    total_time_ms: int = 0
    error_message: str = ""
    created_at: str
    updated_at: str


class PaperDetail(PaperSummary):
    file_hash: str
    job: ProcessingJob | None = None


class UploadResponse(BaseModel):
    papers: list[PaperSummary]
    errors: list[dict[str, str]] = Field(default_factory=list)
