"""SQLite database initialization and connection management."""

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import get_settings

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS papers (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    filename TEXT NOT NULL,
    file_path TEXT NOT NULL,
    file_hash TEXT NOT NULL,
    file_size_bytes INTEGER NOT NULL,
    page_count INTEGER DEFAULT 0,
    status TEXT NOT NULL DEFAULT 'uploaded',
    processing_stage TEXT DEFAULT '',
    error_message TEXT DEFAULT '',
    is_scanned INTEGER NOT NULL DEFAULT 0,
    uploaded_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_papers_hash ON papers(file_hash);
CREATE INDEX IF NOT EXISTS idx_papers_status ON papers(status);

CREATE TABLE IF NOT EXISTS paper_pages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id TEXT NOT NULL,
    page_number INTEGER NOT NULL,
    text_content TEXT NOT NULL,
    char_count INTEGER NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    UNIQUE(paper_id, page_number)
);

CREATE TABLE IF NOT EXISTS paper_sections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id TEXT NOT NULL,
    section_index INTEGER NOT NULL,
    heading TEXT NOT NULL,
    start_page INTEGER NOT NULL,
    end_page INTEGER NOT NULL,
    content TEXT NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS processing_jobs (
    id TEXT PRIMARY KEY,
    paper_id TEXT NOT NULL,
    status TEXT NOT NULL,
    current_stage TEXT NOT NULL,
    completed_stages_json TEXT NOT NULL DEFAULT '[]',
    chunks_total INTEGER NOT NULL DEFAULT 0,
    chunks_completed INTEGER NOT NULL DEFAULT 0,
    ai_requests_count INTEGER NOT NULL DEFAULT 0,
    prompt_tokens_used INTEGER NOT NULL DEFAULT 0,
    completion_tokens_used INTEGER NOT NULL DEFAULT 0,
    total_tokens_used INTEGER NOT NULL DEFAULT 0,
    extraction_time_ms INTEGER DEFAULT 0,
    ai_time_ms INTEGER DEFAULT 0,
    total_time_ms INTEGER DEFAULT 0,
    error_message TEXT DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS chunk_extractions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    section_heading TEXT NOT NULL,
    start_page INTEGER NOT NULL,
    end_page INTEGER NOT NULL,
    extracted_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    UNIQUE(paper_id, chunk_index)
);

CREATE TABLE IF NOT EXISTS synthesis_batches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    paper_id TEXT NOT NULL,
    batch_index INTEGER NOT NULL,
    extracted_json TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE,
    UNIQUE(paper_id, batch_index)
);

CREATE TABLE IF NOT EXISTS methodology_profiles (
    paper_id TEXT PRIMARY KEY,
    overview_json TEXT NOT NULL,
    methodology_json TEXT NOT NULL,
    evaluation_json TEXT NOT NULL,
    limitations_json TEXT NOT NULL,
    ai_provider TEXT NOT NULL,
    ai_model TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS evidence_passages (
    id TEXT PRIMARY KEY,
    paper_id TEXT NOT NULL,
    section_category TEXT NOT NULL,
    claim TEXT NOT NULL,
    page_number INTEGER,
    passage TEXT NOT NULL,
    verification_status TEXT NOT NULL,
    source_type TEXT NOT NULL DEFAULT 'author_stated',
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_evidence_paper ON evidence_passages(paper_id);

CREATE TABLE IF NOT EXISTS reproducibility_audits (
    paper_id TEXT PRIMARY KEY,
    criteria_json TEXT NOT NULL,
    summary_note TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (paper_id) REFERENCES papers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS paper_comparisons (
    id TEXT PRIMARY KEY,
    paper_ids_json TEXT NOT NULL,
    comparison_json TEXT NOT NULL,
    ai_provider TEXT NOT NULL,
    ai_model TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS research_gap_analyses (
    id TEXT PRIMARY KEY,
    paper_ids_json TEXT NOT NULL,
    gaps_json TEXT NOT NULL,
    ai_provider TEXT NOT NULL,
    ai_model TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS reports (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL,
    report_type TEXT NOT NULL,
    paper_ids_json TEXT NOT NULL,
    comparison_id TEXT,
    gap_analysis_id TEXT,
    markdown_content TEXT NOT NULL,
    pdf_path TEXT DEFAULT '',
    created_at TEXT NOT NULL
);
"""


def init_database(db_path: Path | None = None) -> None:
    """Create database directories and initialize all tables."""
    settings = get_settings()
    target_path = db_path or settings.resolved_database_path
    target_path.parent.mkdir(parents=True, exist_ok=True)
    settings.resolved_upload_dir.mkdir(parents=True, exist_ok=True)
    settings.resolved_reports_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(target_path), check_same_thread=False)
    try:
        conn.executescript(SCHEMA_SQL)
        # Safe additive migrations for existing DB files
        existing_cols = {
            row[1] for row in conn.execute("PRAGMA table_info(processing_jobs)").fetchall()
        }
        for col in ("prompt_tokens_used", "completion_tokens_used", "total_tokens_used"):
            if col not in existing_cols:
                conn.execute(
                    f"ALTER TABLE processing_jobs ADD COLUMN {col} INTEGER NOT NULL DEFAULT 0"
                )
        conn.commit()
    finally:
        conn.close()


@contextmanager
def get_db(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a SQLite connection with foreign keys enabled and Row factory."""
    settings = get_settings()
    target_path = db_path or settings.resolved_database_path
    conn = sqlite3.connect(str(target_path), check_same_thread=False, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
