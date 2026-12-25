"""Performance benchmark for 5, 10, 25, and 50-page PDFs and sample paper generator."""

import sys
import tempfile
import time
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.services.chunker import build_chunks, identify_sections
from app.services.pdf_extractor import extract_pdf
from tests.conftest import create_academic_pdf


def run_benchmark() -> None:
    sample_dir = BACKEND_DIR.parent / "sample_papers"
    sample_dir.mkdir(parents=True, exist_ok=True)

    # Generate 2 realistic sample papers for user demonstration
    create_academic_pdf(
        sample_dir / "sample_5p_ast_gnn_defect_prediction.pdf",
        title="AST-GNN: Graph Neural Networks for Software Defect Prediction",
        num_pages=5,
    )
    create_academic_pdf(
        sample_dir / "sample_10p_transformer_code_summarization.pdf",
        title="Cross-Project Transformer Models for Automated Code Summarization",
        num_pages=10,
    )

    print("Page Count | Extraction Time (ms) | Sections | Chunks | Total Chars")
    print("-" * 70)
    with tempfile.TemporaryDirectory() as tmp:
        for pages in [5, 10, 25, 50]:
            pdf_path = create_academic_pdf(
                Path(tmp) / f"bench_{pages}p.pdf",
                title=f"Benchmark Research Paper ({pages} Pages)",
                num_pages=pages,
            )
            t0 = time.perf_counter()
            ext = extract_pdf(pdf_path, pdf_path.name)
            sections = identify_sections(ext.pages)
            chunks = build_chunks(sections)
            elapsed_ms = (time.perf_counter() - t0) * 1000
            total_chars = sum(p.char_count for p in ext.pages)
            print(f"{pages:10d} | {elapsed_ms:20.2f} | {len(sections):8d} | {len(chunks):6d} | {total_chars:11d}")


if __name__ == "__main__":
    run_benchmark()
