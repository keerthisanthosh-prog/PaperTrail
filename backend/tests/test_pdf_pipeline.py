"""Tests for PDF extraction, section identification, chunking, and scanned PDF detection."""

from pathlib import Path
import pytest

from app.services.chunker import build_chunks, identify_sections
from app.services.pdf_extractor import PDFValidationError, ScannedPDFError, extract_pdf
from tests.conftest import create_academic_pdf, create_scanned_pdf


@pytest.mark.parametrize("pages", [5, 10, 25, 50])
def test_extract_and_chunk_multi_page_pdfs(tmp_path: Path, pages: int):
    pdf_path = create_academic_pdf(
        tmp_path / f"paper_{pages}p.pdf",
        title=f"Graph Neural Networks for Defect Prediction ({pages}p)",
        num_pages=pages,
    )
    result = extract_pdf(pdf_path, pdf_path.name)
    assert result.page_count == pages
    assert not result.is_scanned
    assert len(result.pages) == pages
    assert result.pages[0].page_number == 1
    assert result.pages[-1].page_number == pages

    sections = identify_sections(result.pages)
    assert len(sections) >= 4

    chunks = build_chunks(sections)
    assert len(chunks) >= 1
    for c in chunks:
        assert 1 <= c.start_page <= c.end_page <= pages
        assert len(c.text) > 0


def test_detects_scanned_pdf(tmp_path: Path):
    scanned_path = create_scanned_pdf(tmp_path / "scanned.pdf")
    with pytest.raises(ScannedPDFError, match="OCR is required"):
        extract_pdf(scanned_path, "scanned.pdf")


def test_rejects_invalid_pdf_file(tmp_path: Path):
    bad_file = tmp_path / "not_a_pdf.pdf"
    bad_file.write_text("This is plain text, not a PDF.", encoding="utf-8")
    with pytest.raises(PDFValidationError):
        extract_pdf(bad_file, "not_a_pdf.pdf")
