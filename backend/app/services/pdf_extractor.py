"""PyMuPDF-based PDF text extraction, hashing, and scanned-PDF detection."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from app.config import get_settings
from app.models.paper import PaperPage


class PDFValidationError(Exception):
    """Raised when an uploaded file is not a valid readable PDF."""


class ScannedPDFError(Exception):
    """Raised when a PDF has insufficient extractable text and requires OCR."""


@dataclass
class ExtractionResult:
    title_candidate: str
    page_count: int
    pages: list[PaperPage]
    is_scanned: bool


def compute_file_hash(file_path: Path) -> str:
    """Compute SHA-256 hex digest for a file."""
    hasher = hashlib.sha256()
    with file_path.open("rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def validate_pdf_bytes(header_bytes: bytes) -> bool:
    """Verify PDF magic bytes."""
    return header_bytes.lstrip().startswith(b"%PDF-")


def _clean_text(text: str) -> str:
    """Normalize whitespace while preserving paragraph boundaries."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    # Fix hyphenated line breaks common in two-column academic PDFs
    text = re.sub(r"(\w)-\n(\w)", r"\1\2", text)
    # Collapse excessive blank lines to double newline
    text = re.sub(r"\n{3,}", "\n\n", text)
    # Collapse multiple spaces/tabs on the same line
    lines = [re.sub(r"[ \t]{2,}", " ", line).strip() for line in text.split("\n")]
    return "\n".join(lines).strip()


def _infer_title(doc: pymupdf.Document, first_page_text: str, fallback_filename: str) -> str:
    meta_title = (doc.metadata or {}).get("title", "").strip()
    generic_titles = {"untitled", "microsoft word", "latex", "document", "pdf"}
    if meta_title and len(meta_title) > 6 and meta_title.lower() not in generic_titles:
        if not meta_title.lower().endswith(".pdf"):
            return meta_title[:240]

    # Try largest font span on page 1
    try:
        page0 = doc[0]
        blocks = page0.get_text("dict").get("blocks", [])
        candidates: list[tuple[float, str]] = []
        for b in blocks:
            if b.get("type") != 0:
                continue
            for line in b.get("lines", []):
                line_text_parts = []
                max_size = 0.0
                for span in line.get("spans", []):
                    t = span.get("text", "").strip()
                    if t:
                        line_text_parts.append(t)
                        max_size = max(max_size, float(span.get("size", 0.0)))
                joined = " ".join(line_text_parts).strip()
                if joined and len(joined) > 8 and max_size >= 11.0:
                    candidates.append((max_size, joined))
        if candidates:
            top_size = max(c[0] for c in candidates)
            top_lines = [c[1] for c in candidates if c[0] >= top_size - 0.8]
            title_guess = " ".join(top_lines[:3]).strip()
            if 8 <= len(title_guess) <= 220:
                return title_guess
    except Exception:
        pass

    for line in first_page_text.splitlines():
        clean = line.strip()
        if 10 <= len(clean) <= 180:
            return clean

    return Path(fallback_filename).stem.replace("_", " ").replace("-", " ").strip() or "Untitled Paper"


def extract_pdf(file_path: Path, fallback_filename: str = "paper.pdf") -> ExtractionResult:
    """Extract page-by-page text from a PDF and detect scanned/image-only documents."""
    settings = get_settings()
    if not file_path.exists():
        raise PDFValidationError("PDF file not found on disk.")

    with file_path.open("rb") as f:
        header = f.read(1024)
    if not validate_pdf_bytes(header):
        raise PDFValidationError("Invalid file format: file does not have a valid PDF header.")

    try:
        doc = pymupdf.open(str(file_path))
    except Exception as exc:
        raise PDFValidationError(f"Could not open PDF document: {exc}") from exc

    try:
        if doc.is_encrypted:
            raise PDFValidationError("PDF is password-protected or encrypted and cannot be extracted.")

        page_count = len(doc)
        if page_count == 0:
            raise PDFValidationError("PDF contains zero pages.")

        pages: list[PaperPage] = []
        total_chars = 0
        low_text_pages = 0

        for idx in range(page_count):
            page = doc[idx]
            raw_text = page.get_text("text", sort=True) or ""
            cleaned = _clean_text(raw_text)

            char_count = len(cleaned)
            total_chars += char_count
            if char_count < 25:
                low_text_pages += 1

            pages.append(
                PaperPage(
                    page_number=idx + 1,
                    text_content=cleaned,
                    char_count=char_count,
                )
            )

        avg_chars = total_chars / page_count
        mostly_empty = (low_text_pages / page_count) >= 0.8 and avg_chars < settings.min_chars_per_page_for_text_pdf
        is_scanned = total_chars < 50 or avg_chars < settings.min_chars_per_page_for_text_pdf or mostly_empty

        if is_scanned:
            raise ScannedPDFError(
                "Insufficient extractable text detected. This PDF appears to be scanned or image-only; "
                "OCR is required before methodology analysis can proceed."
            )

        title_candidate = _infer_title(doc, pages[0].text_content if pages else "", fallback_filename)
        return ExtractionResult(
            title_candidate=title_candidate,
            page_count=page_count,
            pages=pages,
            is_scanned=False,
        )
    finally:
        doc.close()
