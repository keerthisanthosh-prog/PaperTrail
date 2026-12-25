"""SQLite CRUD operations for papers, pages, sections, jobs, profiles, comparisons, gaps, and reports."""

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.database import get_db
from app.models.analysis import (
    EvidenceItem,
    EvaluationData,
    LimitationsData,
    MethodologyProfileData,
    MethodologyProfileResponse,
    ReproducibilityAuditOutput,
    ReproducibilityAuditResponse,
    ResearchOverview,
)
from app.models.comparison import ComparisonOutput, ComparisonResponse
from app.models.gaps import ResearchGapOutput, ResearchGapResponse
from app.models.paper import (
    PaperDetail,
    PaperPage,
    PaperSection,
    PaperStatus,
    PaperSummary,
    ProcessingJob,
)
from app.models.report import ReportResponse, ReportType


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------------------
# Papers
# ---------------------------------------------------------------------------

def create_paper(
    *,
    paper_id: str,
    title: str,
    filename: str,
    file_path: str,
    file_hash: str,
    file_size_bytes: int,
    db_path: Path | None = None,
) -> PaperSummary:
    ts = now_iso()
    with get_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO papers (
                id, title, filename, file_path, file_hash, file_size_bytes,
                page_count, status, processing_stage, error_message, is_scanned,
                uploaded_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, '', '', 0, ?, ?)
            """,
            (paper_id, title, filename, file_path, file_hash, file_size_bytes, PaperStatus.UPLOADED.value, ts, ts),
        )
    return PaperSummary(
        id=paper_id,
        title=title,
        filename=filename,
        file_size_bytes=file_size_bytes,
        page_count=0,
        status=PaperStatus.UPLOADED,
        processing_stage="",
        error_message="",
        is_scanned=False,
        uploaded_at=ts,
        updated_at=ts,
    )


def _row_to_paper_summary(row: Any) -> PaperSummary:
    return PaperSummary(
        id=row["id"],
        title=row["title"],
        filename=row["filename"],
        file_size_bytes=row["file_size_bytes"],
        page_count=row["page_count"],
        status=PaperStatus(row["status"]),
        processing_stage=row["processing_stage"] or "",
        error_message=row["error_message"] or "",
        is_scanned=bool(row["is_scanned"]),
        uploaded_at=row["uploaded_at"],
        updated_at=row["updated_at"],
    )


def list_papers(search: str = "", db_path: Path | None = None) -> list[PaperSummary]:
    with get_db(db_path) as conn:
        if search.strip():
            pattern = f"%{search.strip()}%"
            rows = conn.execute(
                "SELECT * FROM papers WHERE title LIKE ? OR filename LIKE ? ORDER BY uploaded_at DESC",
                (pattern, pattern),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM papers ORDER BY uploaded_at DESC").fetchall()
    return [_row_to_paper_summary(r) for r in rows]


def get_paper(paper_id: str, db_path: Path | None = None) -> PaperDetail | None:
    with get_db(db_path) as conn:
        row = conn.execute("SELECT * FROM papers WHERE id = ?", (paper_id,)).fetchone()
        if not row:
            return None
        job_row = conn.execute(
            "SELECT * FROM processing_jobs WHERE paper_id = ? ORDER BY created_at DESC LIMIT 1",
            (paper_id,),
        ).fetchone()

    summary = _row_to_paper_summary(row)
    job = _row_to_job(job_row) if job_row else None
    return PaperDetail(**summary.model_dump(), file_hash=row["file_hash"], job=job)


def get_paper_file_path(paper_id: str, db_path: Path | None = None) -> str | None:
    with get_db(db_path) as conn:
        row = conn.execute("SELECT file_path FROM papers WHERE id = ?", (paper_id,)).fetchone()
        return row["file_path"] if row else None


def find_completed_paper_by_hash(file_hash: str, exclude_paper_id: str, db_path: Path | None = None) -> str | None:
    """Return an existing completed paper ID with identical SHA-256 hash for cache reuse."""
    with get_db(db_path) as conn:
        row = conn.execute(
            "SELECT id FROM papers WHERE file_hash = ? AND status = ? AND id != ? LIMIT 1",
            (file_hash, PaperStatus.COMPLETED.value, exclude_paper_id),
        ).fetchone()
        return row["id"] if row else None


def update_paper_status(
    paper_id: str,
    *,
    status: PaperStatus,
    processing_stage: str = "",
    error_message: str = "",
    page_count: int | None = None,
    title: str | None = None,
    is_scanned: bool | None = None,
    db_path: Path | None = None,
) -> None:
    ts = now_iso()
    fields = ["status = ?", "processing_stage = ?", "error_message = ?", "updated_at = ?"]
    params: list[Any] = [status.value, processing_stage, error_message, ts]
    if page_count is not None:
        fields.append("page_count = ?")
        params.append(page_count)
    if title is not None and title.strip():
        fields.append("title = ?")
        params.append(title.strip())
    if is_scanned is not None:
        fields.append("is_scanned = ?")
        params.append(1 if is_scanned else 0)
    params.append(paper_id)

    with get_db(db_path) as conn:
        conn.execute(f"UPDATE papers SET {', '.join(fields)} WHERE id = ?", tuple(params))


def delete_paper(paper_id: str, db_path: Path | None = None) -> str | None:
    with get_db(db_path) as conn:
        row = conn.execute("SELECT file_path FROM papers WHERE id = ?", (paper_id,)).fetchone()
        if not row:
            return None
        file_path = row["file_path"]
        conn.execute("DELETE FROM papers WHERE id = ?", (paper_id,))
        return file_path


# ---------------------------------------------------------------------------
# Pages, Sections, Jobs & Chunks
# ---------------------------------------------------------------------------

def save_paper_pages(paper_id: str, pages: list[PaperPage], db_path: Path | None = None) -> None:
    with get_db(db_path) as conn:
        conn.execute("DELETE FROM paper_pages WHERE paper_id = ?", (paper_id,))
        conn.executemany(
            "INSERT INTO paper_pages (paper_id, page_number, text_content, char_count) VALUES (?, ?, ?, ?)",
            [(paper_id, p.page_number, p.text_content, p.char_count) for p in pages],
        )


def get_paper_pages(paper_id: str, db_path: Path | None = None) -> list[PaperPage]:
    with get_db(db_path) as conn:
        rows = conn.execute(
            "SELECT page_number, text_content, char_count FROM paper_pages WHERE paper_id = ? ORDER BY page_number ASC",
            (paper_id,),
        ).fetchall()
    return [PaperPage(page_number=r["page_number"], text_content=r["text_content"], char_count=r["char_count"]) for r in rows]


def save_paper_sections(paper_id: str, sections: list[PaperSection], db_path: Path | None = None) -> None:
    with get_db(db_path) as conn:
        conn.execute("DELETE FROM paper_sections WHERE paper_id = ?", (paper_id,))
        conn.executemany(
            """
            INSERT INTO paper_sections (paper_id, section_index, heading, start_page, end_page, content)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [(paper_id, s.section_index, s.heading, s.start_page, s.end_page, s.content) for s in sections],
        )


def get_paper_sections(paper_id: str, db_path: Path | None = None) -> list[PaperSection]:
    with get_db(db_path) as conn:
        rows = conn.execute(
            "SELECT section_index, heading, start_page, end_page, content FROM paper_sections WHERE paper_id = ? ORDER BY section_index ASC",
            (paper_id,),
        ).fetchall()
    return [
        PaperSection(
            section_index=r["section_index"],
            heading=r["heading"],
            start_page=r["start_page"],
            end_page=r["end_page"],
            content=r["content"],
        )
        for r in rows
    ]


def _row_to_job(row: Any) -> ProcessingJob:
    return ProcessingJob(
        id=row["id"],
        paper_id=row["paper_id"],
        status=row["status"],
        current_stage=row["current_stage"],
        completed_stages=json.loads(row["completed_stages_json"] or "[]"),
        chunks_total=row["chunks_total"],
        chunks_completed=row["chunks_completed"],
        ai_requests_count=row["ai_requests_count"],
        prompt_tokens_used=row["prompt_tokens_used"] if "prompt_tokens_used" in row.keys() else 0,
        completion_tokens_used=row["completion_tokens_used"] if "completion_tokens_used" in row.keys() else 0,
        total_tokens_used=row["total_tokens_used"] if "total_tokens_used" in row.keys() else 0,
        extraction_time_ms=row["extraction_time_ms"] or 0,
        ai_time_ms=row["ai_time_ms"] or 0,
        total_time_ms=row["total_time_ms"] or 0,
        error_message=row["error_message"] or "",
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def create_or_get_latest_job(paper_id: str, db_path: Path | None = None) -> ProcessingJob:
    with get_db(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM processing_jobs WHERE paper_id = ? ORDER BY created_at DESC LIMIT 1",
            (paper_id,),
        ).fetchone()
        if row:
            return _row_to_job(row)
        job_id = str(uuid.uuid4())
        ts = now_iso()
        conn.execute(
            """
            INSERT INTO processing_jobs (
                id, paper_id, status, current_stage, completed_stages_json,
                chunks_total, chunks_completed, ai_requests_count,
                extraction_time_ms, ai_time_ms, total_time_ms, error_message,
                created_at, updated_at
            ) VALUES (?, ?, 'pending', 'Queued', '[]', 0, 0, 0, 0, 0, 0, '', ?, ?)
            """,
            (job_id, paper_id, ts, ts),
        )
        new_row = conn.execute("SELECT * FROM processing_jobs WHERE id = ?", (job_id,)).fetchone()
        return _row_to_job(new_row)


def update_job(
    job_id: str,
    *,
    status: str | None = None,
    current_stage: str | None = None,
    completed_stages: list[str] | None = None,
    chunks_total: int | None = None,
    chunks_completed: int | None = None,
    ai_requests_count: int | None = None,
    prompt_tokens_used: int | None = None,
    completion_tokens_used: int | None = None,
    total_tokens_used: int | None = None,
    extraction_time_ms: int | None = None,
    ai_time_ms: int | None = None,
    total_time_ms: int | None = None,
    error_message: str | None = None,
    db_path: Path | None = None,
) -> None:
    fields = ["updated_at = ?"]
    params: list[Any] = [now_iso()]
    if status is not None:
        fields.append("status = ?")
        params.append(status)
    if current_stage is not None:
        fields.append("current_stage = ?")
        params.append(current_stage)
    if completed_stages is not None:
        fields.append("completed_stages_json = ?")
        params.append(json.dumps(completed_stages))
    if chunks_total is not None:
        fields.append("chunks_total = ?")
        params.append(chunks_total)
    if chunks_completed is not None:
        fields.append("chunks_completed = ?")
        params.append(chunks_completed)
    if ai_requests_count is not None:
        fields.append("ai_requests_count = ?")
        params.append(ai_requests_count)
    if prompt_tokens_used is not None:
        fields.append("prompt_tokens_used = ?")
        params.append(prompt_tokens_used)
    if completion_tokens_used is not None:
        fields.append("completion_tokens_used = ?")
        params.append(completion_tokens_used)
    if total_tokens_used is not None:
        fields.append("total_tokens_used = ?")
        params.append(total_tokens_used)
    if extraction_time_ms is not None:
        fields.append("extraction_time_ms = ?")
        params.append(extraction_time_ms)
    if ai_time_ms is not None:
        fields.append("ai_time_ms = ?")
        params.append(ai_time_ms)
    if total_time_ms is not None:
        fields.append("total_time_ms = ?")
        params.append(total_time_ms)
    if error_message is not None:
        fields.append("error_message = ?")
        params.append(error_message)

    params.append(job_id)
    with get_db(db_path) as conn:
        conn.execute(f"UPDATE processing_jobs SET {', '.join(fields)} WHERE id = ?", tuple(params))


def save_chunk_extraction(
    paper_id: str,
    chunk_index: int,
    section_heading: str,
    start_page: int,
    end_page: int,
    extracted_data: dict[str, Any],
    db_path: Path | None = None,
) -> None:
    ts = now_iso()
    with get_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO chunk_extractions (
                paper_id, chunk_index, section_heading, start_page, end_page, extracted_json, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(paper_id, chunk_index) DO UPDATE SET
                section_heading = excluded.section_heading,
                start_page = excluded.start_page,
                end_page = excluded.end_page,
                extracted_json = excluded.extracted_json,
                created_at = excluded.created_at
            """,
            (paper_id, chunk_index, section_heading, start_page, end_page, json.dumps(extracted_data), ts),
        )


def get_chunk_extractions(paper_id: str, db_path: Path | None = None) -> dict[int, dict[str, Any]]:
    with get_db(db_path) as conn:
        rows = conn.execute(
            "SELECT chunk_index, extracted_json FROM chunk_extractions WHERE paper_id = ? ORDER BY chunk_index ASC",
            (paper_id,),
        ).fetchall()
    return {int(r["chunk_index"]): json.loads(r["extracted_json"]) for r in rows}


def save_synthesis_batch(
    paper_id: str,
    batch_index: int,
    extracted_data: dict[str, Any],
    db_path: Path | None = None,
) -> None:
    ts = now_iso()
    with get_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO synthesis_batches (paper_id, batch_index, extracted_json, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(paper_id, batch_index) DO UPDATE SET
                extracted_json = excluded.extracted_json,
                created_at = excluded.created_at
            """,
            (paper_id, batch_index, json.dumps(extracted_data), ts),
        )


def get_synthesis_batches(paper_id: str, db_path: Path | None = None) -> dict[int, dict[str, Any]]:
    with get_db(db_path) as conn:
        rows = conn.execute(
            "SELECT batch_index, extracted_json FROM synthesis_batches WHERE paper_id = ? ORDER BY batch_index ASC",
            (paper_id,),
        ).fetchall()
    return {int(r["batch_index"]): json.loads(r["extracted_json"]) for r in rows}


def clear_synthesis_batches(paper_id: str, db_path: Path | None = None) -> None:
    with get_db(db_path) as conn:
        conn.execute("DELETE FROM synthesis_batches WHERE paper_id = ?", (paper_id,))


# ---------------------------------------------------------------------------
# Methodology Profile, Evidence & Reproducibility Audit
# ---------------------------------------------------------------------------

def save_methodology_profile(
    paper_id: str,
    overview: ResearchOverview,
    methodology: MethodologyProfileData,
    evaluation: EvaluationData,
    limitations: LimitationsData,
    evidence: list[EvidenceItem],
    ai_provider: str,
    ai_model: str,
    db_path: Path | None = None,
) -> None:
    ts = now_iso()
    with get_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO methodology_profiles (
                paper_id, overview_json, methodology_json, evaluation_json, limitations_json,
                ai_provider, ai_model, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(paper_id) DO UPDATE SET
                overview_json = excluded.overview_json,
                methodology_json = excluded.methodology_json,
                evaluation_json = excluded.evaluation_json,
                limitations_json = excluded.limitations_json,
                ai_provider = excluded.ai_provider,
                ai_model = excluded.ai_model,
                updated_at = excluded.updated_at
            """,
            (
                paper_id,
                overview.model_dump_json(),
                methodology.model_dump_json(),
                evaluation.model_dump_json(),
                limitations.model_dump_json(),
                ai_provider,
                ai_model,
                ts,
                ts,
            ),
        )
        conn.execute("DELETE FROM evidence_passages WHERE paper_id = ?", (paper_id,))
        for item in evidence:
            ev_id = item.id or str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO evidence_passages (
                    id, paper_id, section_category, claim, page_number, passage, verification_status, source_type
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ev_id,
                    paper_id,
                    item.section_category,
                    item.claim,
                    item.page_number,
                    item.passage,
                    item.verification_status.value,
                    item.source_type.value,
                ),
            )


def get_methodology_profile(paper_id: str, db_path: Path | None = None) -> MethodologyProfileResponse | None:
    with get_db(db_path) as conn:
        row = conn.execute("SELECT * FROM methodology_profiles WHERE paper_id = ?", (paper_id,)).fetchone()
        if not row:
            return None
        ev_rows = conn.execute("SELECT * FROM evidence_passages WHERE paper_id = ?", (paper_id,)).fetchall()

    evidence = [
        EvidenceItem(
            id=r["id"],
            section_category=r["section_category"],
            claim=r["claim"],
            page_number=r["page_number"],
            passage=r["passage"],
            verification_status=r["verification_status"],
            source_type=r["source_type"],
        )
        for r in ev_rows
    ]

    return MethodologyProfileResponse(
        paper_id=paper_id,
        overview=ResearchOverview.model_validate_json(row["overview_json"]),
        methodology=MethodologyProfileData.model_validate_json(row["methodology_json"]),
        evaluation=EvaluationData.model_validate_json(row["evaluation_json"]),
        limitations=LimitationsData.model_validate_json(row["limitations_json"]),
        evidence=evidence,
        ai_provider=row["ai_provider"],
        ai_model=row["ai_model"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def save_reproducibility_audit(
    paper_id: str,
    audit: ReproducibilityAuditOutput,
    db_path: Path | None = None,
) -> None:
    ts = now_iso()
    criteria_json = json.dumps([c.model_dump(mode="json") for c in audit.criteria])
    with get_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO reproducibility_audits (paper_id, criteria_json, summary_note, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(paper_id) DO UPDATE SET
                criteria_json = excluded.criteria_json,
                summary_note = excluded.summary_note,
                updated_at = excluded.updated_at
            """,
            (paper_id, criteria_json, audit.summary_note, ts, ts),
        )


def get_reproducibility_audit(paper_id: str, db_path: Path | None = None) -> ReproducibilityAuditResponse | None:
    with get_db(db_path) as conn:
        row = conn.execute("SELECT * FROM reproducibility_audits WHERE paper_id = ?", (paper_id,)).fetchone()
        if not row:
            return None
    raw_criteria = json.loads(row["criteria_json"])
    audit = ReproducibilityAuditOutput.model_validate({"criteria": raw_criteria, "summary_note": row["summary_note"]})
    return ReproducibilityAuditResponse(
        paper_id=paper_id,
        criteria=audit.criteria,
        summary_note=audit.summary_note,
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


# ---------------------------------------------------------------------------
# Comparisons, Gaps & Reports
# ---------------------------------------------------------------------------

def save_comparison(
    comparison_id: str,
    paper_ids: list[str],
    output: ComparisonOutput,
    ai_provider: str,
    ai_model: str,
    db_path: Path | None = None,
) -> ComparisonResponse:
    ts = now_iso()
    with get_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO paper_comparisons (id, paper_ids_json, comparison_json, ai_provider, ai_model, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (comparison_id, json.dumps(paper_ids), output.model_dump_json(), ai_provider, ai_model, ts),
        )
    return ComparisonResponse(
        id=comparison_id,
        paper_ids=paper_ids,
        ai_provider=ai_provider,
        ai_model=ai_model,
        created_at=ts,
        **output.model_dump(),
    )


def list_comparisons(db_path: Path | None = None) -> list[ComparisonResponse]:
    with get_db(db_path) as conn:
        rows = conn.execute("SELECT * FROM paper_comparisons ORDER BY created_at DESC").fetchall()
    results: list[ComparisonResponse] = []
    for r in rows:
        out = ComparisonOutput.model_validate_json(r["comparison_json"])
        results.append(
            ComparisonResponse(
                id=r["id"],
                paper_ids=json.loads(r["paper_ids_json"]),
                ai_provider=r["ai_provider"],
                ai_model=r["ai_model"],
                created_at=r["created_at"],
                **out.model_dump(),
            )
        )
    return results


def get_comparison(comparison_id: str, db_path: Path | None = None) -> ComparisonResponse | None:
    with get_db(db_path) as conn:
        r = conn.execute("SELECT * FROM paper_comparisons WHERE id = ?", (comparison_id,)).fetchone()
        if not r:
            return None
    out = ComparisonOutput.model_validate_json(r["comparison_json"])
    return ComparisonResponse(
        id=r["id"],
        paper_ids=json.loads(r["paper_ids_json"]),
        ai_provider=r["ai_provider"],
        ai_model=r["ai_model"],
        created_at=r["created_at"],
        **out.model_dump(),
    )


def save_gap_analysis(
    gap_id: str,
    paper_ids: list[str],
    output: ResearchGapOutput,
    ai_provider: str,
    ai_model: str,
    db_path: Path | None = None,
) -> ResearchGapResponse:
    ts = now_iso()
    with get_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO research_gap_analyses (id, paper_ids_json, gaps_json, ai_provider, ai_model, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (gap_id, json.dumps(paper_ids), output.model_dump_json(), ai_provider, ai_model, ts),
        )
    return ResearchGapResponse(
        id=gap_id,
        paper_ids=paper_ids,
        ai_provider=ai_provider,
        ai_model=ai_model,
        created_at=ts,
        **output.model_dump(),
    )


def list_gap_analyses(db_path: Path | None = None) -> list[ResearchGapResponse]:
    with get_db(db_path) as conn:
        rows = conn.execute("SELECT * FROM research_gap_analyses ORDER BY created_at DESC").fetchall()
    results: list[ResearchGapResponse] = []
    for r in rows:
        out = ResearchGapOutput.model_validate_json(r["gaps_json"])
        results.append(
            ResearchGapResponse(
                id=r["id"],
                paper_ids=json.loads(r["paper_ids_json"]),
                ai_provider=r["ai_provider"],
                ai_model=r["ai_model"],
                created_at=r["created_at"],
                **out.model_dump(),
            )
        )
    return results


def get_gap_analysis(gap_id: str, db_path: Path | None = None) -> ResearchGapResponse | None:
    with get_db(db_path) as conn:
        r = conn.execute("SELECT * FROM research_gap_analyses WHERE id = ?", (gap_id,)).fetchone()
        if not r:
            return None
    out = ResearchGapOutput.model_validate_json(r["gaps_json"])
    return ResearchGapResponse(
        id=r["id"],
        paper_ids=json.loads(r["paper_ids_json"]),
        ai_provider=r["ai_provider"],
        ai_model=r["ai_model"],
        created_at=r["created_at"],
        **out.model_dump(),
    )


def save_report(
    report_id: str,
    title: str,
    report_type: ReportType,
    paper_ids: list[str],
    comparison_id: str | None,
    gap_analysis_id: str | None,
    markdown_content: str,
    pdf_path: str,
    db_path: Path | None = None,
) -> ReportResponse:
    ts = now_iso()
    with get_db(db_path) as conn:
        conn.execute(
            """
            INSERT INTO reports (
                id, title, report_type, paper_ids_json, comparison_id, gap_analysis_id,
                markdown_content, pdf_path, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                report_id,
                title,
                report_type.value,
                json.dumps(paper_ids),
                comparison_id,
                gap_analysis_id,
                markdown_content,
                pdf_path,
                ts,
            ),
        )
    return ReportResponse(
        id=report_id,
        title=title,
        report_type=report_type,
        paper_ids=paper_ids,
        comparison_id=comparison_id,
        gap_analysis_id=gap_analysis_id,
        markdown_content=markdown_content,
        has_pdf=bool(pdf_path),
        created_at=ts,
    )


def list_reports(db_path: Path | None = None) -> list[ReportResponse]:
    with get_db(db_path) as conn:
        rows = conn.execute("SELECT * FROM reports ORDER BY created_at DESC").fetchall()
    return [
        ReportResponse(
            id=r["id"],
            title=r["title"],
            report_type=ReportType(r["report_type"]),
            paper_ids=json.loads(r["paper_ids_json"]),
            comparison_id=r["comparison_id"],
            gap_analysis_id=r["gap_analysis_id"],
            markdown_content=r["markdown_content"],
            has_pdf=bool(r["pdf_path"]),
            created_at=r["created_at"],
        )
        for r in rows
    ]


def get_report(report_id: str, db_path: Path | None = None) -> tuple[ReportResponse, str] | None:
    with get_db(db_path) as conn:
        r = conn.execute("SELECT * FROM reports WHERE id = ?", (report_id,)).fetchone()
        if not r:
            return None
    resp = ReportResponse(
        id=r["id"],
        title=r["title"],
        report_type=ReportType(r["report_type"]),
        paper_ids=json.loads(r["paper_ids_json"]),
        comparison_id=r["comparison_id"],
        gap_analysis_id=r["gap_analysis_id"],
        markdown_content=r["markdown_content"],
        has_pdf=bool(r["pdf_path"]),
        created_at=r["created_at"],
    )
    return resp, r["pdf_path"]
