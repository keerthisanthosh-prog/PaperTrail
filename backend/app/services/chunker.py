"""Section identification and token-aware chunking preserving page references."""

import math
import re
from dataclasses import dataclass

from app.config import get_settings
from app.models.paper import PaperPage, PaperSection

# Common academic section headings (numbered or standalone)
HEADING_PATTERNS = [
    re.compile(r"^(?:[IVXLC]+|\d+(?:\.\d+)*)\s*[.:]?\s+[A-Z][A-Za-z0-9\s,\-:/()]{2,80}$"),
    re.compile(
        r"^(?:Abstract|Introduction|Background|Related Work|Literature Review|"
        r"Methodology|Methods|Materials and Methods|Proposed Method|Approach|"
        r"System Architecture|Experimental Setup|Experiments|Implementation|"
        r"Evaluation|Results|Results and Discussion|Discussion|"
        r"Limitations|Threats to Validity|Future Work|Conclusion|Conclusions|"
        r"References|Bibliography|Appendix|Acknowledgments?)\s*:?$",
        re.IGNORECASE,
    ),
]

SKIP_FOR_AI_SECTIONS = {"references", "bibliography", "acknowledgments", "acknowledgements"}


def estimate_tokens(text: str) -> int:
    """Conservative token count estimator (~3.2 chars/token for academic & technical text)."""
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 3.2))


@dataclass
class DocumentChunk:
    chunk_index: int
    section_heading: str
    start_page: int
    end_page: int
    text: str
    estimated_tokens: int = 0


def _is_heading(line: str) -> bool:
    s = line.strip()
    if not s or len(s) > 95 or len(s) < 3:
        return False
    if s.endswith(".") and not re.match(r"^\d+\.\s", s):
        return False
    return any(pat.match(s) for pat in HEADING_PATTERNS)


def identify_sections(pages: list[PaperPage]) -> list[PaperSection]:
    """Identify logical research paper sections across extracted pages."""
    sections: list[PaperSection] = []
    current_heading = "Title & Abstract"
    current_start_page = pages[0].page_number if pages else 1
    current_end_page = current_start_page
    buffer: list[str] = []

    def flush_section() -> None:
        content = "\n".join(buffer).strip()
        if content:
            sections.append(
                PaperSection(
                    section_index=len(sections),
                    heading=current_heading,
                    start_page=current_start_page,
                    end_page=current_end_page,
                    content=content,
                )
            )

    for page in pages:
        page_marker = f"[Page {page.page_number}]"
        lines = page.text_content.splitlines()
        page_started_in_buffer = False

        for line in lines:
            stripped = line.strip()
            if _is_heading(stripped):
                flush_section()
                buffer.clear()
                current_heading = stripped
                current_start_page = page.page_number
                current_end_page = page.page_number
                buffer.append(page_marker)
                page_started_in_buffer = True
            else:
                if not page_started_in_buffer:
                    buffer.append(page_marker)
                    page_started_in_buffer = True
                current_end_page = page.page_number
                buffer.append(line)

    flush_section()

    if not sections and pages:
        combined = "\n\n".join(f"[Page {p.page_number}]\n{p.text_content}" for p in pages)
        sections.append(
            PaperSection(
                section_index=0,
                heading="Full Document",
                start_page=pages[0].page_number,
                end_page=pages[-1].page_number,
                content=combined,
            )
        )

    return sections


def _split_unit_by_words(unit: str, max_tokens: int) -> list[str]:
    """Fallback split at word boundaries if a single sentence exceeds max_tokens."""
    words = unit.split()
    pieces: list[str] = []
    buf: list[str] = []
    for w in words:
        candidate = " ".join(buf + [w])
        if buf and estimate_tokens(candidate) > max_tokens:
            pieces.append(" ".join(buf))
            buf = [w]
        else:
            buf.append(w)
    if buf:
        pieces.append(" ".join(buf))
    return pieces


def _split_preserving_sentences_by_tokens(
    text: str, max_tokens: int, overlap_tokens: int
) -> list[str]:
    """Split text into chunks within max_tokens at paragraph/sentence boundaries."""
    if estimate_tokens(text) <= max_tokens:
        return [text]

    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    units: list[str] = []
    for para in paragraphs:
        if estimate_tokens(para) <= max_tokens:
            units.append(para)
        else:
            sentences = re.split(r"(?<=[.!?])\s+", para)
            for s in sentences:
                s_clean = s.strip()
                if not s_clean:
                    continue
                if estimate_tokens(s_clean) <= max_tokens:
                    units.append(s_clean)
                else:
                    units.extend(_split_unit_by_words(s_clean, max_tokens))

    chunks: list[str] = []
    current_parts: list[str] = []
    current_tokens = 0

    for unit in units:
        unit_tokens = estimate_tokens(unit) + 2
        if current_parts and current_tokens + unit_tokens > max_tokens:
            chunk_str = "\n\n".join(current_parts)
            chunks.append(chunk_str)

            overlap_parts: list[str] = []
            overlap_toks = 0
            for prev in reversed(current_parts):
                pt = estimate_tokens(prev) + 2
                if overlap_toks + pt <= overlap_tokens:
                    overlap_parts.insert(0, prev)
                    overlap_toks += pt
                else:
                    break
            current_parts = overlap_parts
            current_tokens = overlap_toks

        current_parts.append(unit)
        current_tokens += unit_tokens

    if current_parts:
        chunks.append("\n\n".join(current_parts))

    return chunks


def _extract_page_span(text: str, fallback_start: int, fallback_end: int) -> tuple[int, int]:
    matches = [int(m) for m in re.findall(r"\[Page (\d+)\]", text)]
    if not matches:
        return fallback_start, fallback_end
    return min(matches), max(matches)


def build_chunks(sections: list[PaperSection]) -> list[DocumentChunk]:
    """Build token-budgeted, section-aware chunks ready for hierarchical AI analysis."""
    settings = get_settings()
    max_tokens = settings.chunk_max_tokens
    overlap_tokens = settings.chunk_overlap_tokens

    chunks: list[DocumentChunk] = []
    merged_heading = ""
    merged_parts: list[str] = []
    merged_start = 1
    merged_end = 1

    def flush_merged() -> None:
        if not merged_parts:
            return
        combined = "\n\n".join(merged_parts).strip()
        for part in _split_preserving_sentences_by_tokens(combined, max_tokens, overlap_tokens):
            s_page, e_page = _extract_page_span(part, merged_start, merged_end)
            chunks.append(
                DocumentChunk(
                    chunk_index=len(chunks),
                    section_heading=merged_heading,
                    start_page=s_page,
                    end_page=e_page,
                    text=part,
                    estimated_tokens=estimate_tokens(part),
                )
            )

    for sec in sections:
        heading_norm = re.sub(r"^\d+(?:\.\d+)*\s*[.:]?\s*", "", sec.heading).strip().lower()
        if heading_norm in SKIP_FOR_AI_SECTIONS:
            continue

        sec_block = f"### {sec.heading} (Pages {sec.start_page}-{sec.end_page})\n{sec.content}"
        current_merged_tokens = estimate_tokens("\n\n".join(merged_parts)) if merged_parts else 0
        block_tokens = estimate_tokens(sec_block)

        # Coalesce small adjacent sections only if combined tokens stay within chunk_max_tokens
        if merged_parts and current_merged_tokens + block_tokens + 4 <= max_tokens:
            merged_heading = f"{merged_heading} / {sec.heading}"[:140]
            merged_parts.append(sec_block)
            merged_end = max(merged_end, sec.end_page)
        else:
            flush_merged()
            merged_heading = sec.heading
            merged_parts = [sec_block]
            merged_start = sec.start_page
            merged_end = sec.end_page

    flush_merged()
    return chunks
