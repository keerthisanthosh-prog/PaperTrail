"""Live end-to-end test against the configured Groq API for 5, 10, and 25-page PDFs."""

import argparse
import asyncio
import logging
import sys
import tempfile
import uuid
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("live_groq_test")

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.database import init_database
from app.repositories import store
from app.services.pdf_extractor import compute_file_hash
from app.services.pipeline import run_paper_pipeline
from tests.conftest import create_academic_pdf


async def run_live_suite(page_counts: list[int]) -> None:
    settings = get_settings()
    logger.info("Active Provider: %s | Model: %s", settings.ai_provider, settings.groq_model)
    logger.info("Chunk max tokens: %d | Concurrency: %d", settings.chunk_max_tokens, settings.ai_max_concurrency)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        db_path = tmp_path / "live_test.db"
        init_database(db_path)

        for pages in page_counts:
            pdf_path = create_academic_pdf(
                tmp_path / f"live_{pages}p.pdf",
                title=f"AST-GNN Defect Prediction Study ({pages} Pages)",
                num_pages=pages,
            )
            paper_id = str(uuid.uuid4())
            store.create_paper(
                paper_id=paper_id,
                title=f"AST-GNN ({pages}p)",
                filename=pdf_path.name,
                file_path=str(pdf_path),
                file_hash=compute_file_hash(pdf_path),
                file_size_bytes=pdf_path.stat().st_size,
                db_path=db_path,
            )
            store.create_or_get_latest_job(paper_id, db_path=db_path)

            await run_paper_pipeline(paper_id, db_path=db_path)

            detail = store.get_paper(paper_id, db_path=db_path)
            profile = store.get_methodology_profile(paper_id, db_path=db_path)
            audit = store.get_reproducibility_audit(paper_id, db_path=db_path)
            job = detail.job if detail else None

            ev_total = len(profile.evidence) if profile else 0
            ev_verified = (
                sum(1 for e in profile.evidence if e.verification_status.value in ("verified", "partial"))
                if profile
                else 0
            )

            logger.info(
                "RESULT | Pages: %2d | Status: %-9s | Extract: %5d ms | AI Req: %2d | "
                "Tokens (in/out/total): %d/%d/%d | AI Time: %6d ms | Total: %6d ms | "
                "Evidence: %d/%d | Repro Criteria: %d",
                pages,
                detail.status.value if detail else "none",
                job.extraction_time_ms if job else 0,
                job.ai_requests_count if job else 0,
                job.prompt_tokens_used if job else 0,
                job.completion_tokens_used if job else 0,
                job.total_tokens_used if job else 0,
                job.ai_time_ms if job else 0,
                job.total_time_ms if job else 0,
                ev_verified,
                ev_total,
                len(audit.criteria) if audit else 0,
            )
            if detail and detail.error_message:
                logger.error("  Error: %s", detail.error_message)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--pages", nargs="+", type=int, default=[5, 10, 25])
    args = parser.parse_args()
    asyncio.run(run_live_suite(args.pages))
