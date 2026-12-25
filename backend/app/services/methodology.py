"""Evidence verification and methodology synthesis helpers."""

import re
import uuid

from app.models.analysis import EvidenceItem, VerificationStatus
from app.models.coercion import NOT_SPECIFIED
from app.models.paper import PaperPage


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-zA-Z0-9\s]", " ", text.lower())).strip()


def _match_score(passage: str, page_text: str) -> float:
    norm_p = _normalize(passage)
    norm_t = _normalize(page_text)
    if not norm_p or not norm_t:
        return 0.0
    if norm_p in norm_t:
        return 1.0
    words_p = [w for w in norm_p.split() if len(w) > 3]
    if not words_p:
        return 0.0
    hits = sum(1 for w in words_p if w in norm_t)
    return hits / len(words_p)


def verify_evidence_items(items: list[EvidenceItem], pages: list[PaperPage]) -> list[EvidenceItem]:
    """Verify extracted evidence passages and page numbers against actual PDF page text."""
    page_map = {p.page_number: p.text_content for p in pages}
    verified_list: list[EvidenceItem] = []

    for item in items:
        ev = item.model_copy()
        if not ev.id:
            ev.id = str(uuid.uuid4())

        if not ev.passage or ev.passage == NOT_SPECIFIED:
            ev.verification_status = VerificationStatus.UNVERIFIED
            verified_list.append(ev)
            continue

        # Check claimed page first
        if ev.page_number and ev.page_number in page_map:
            score = _match_score(ev.passage, page_map[ev.page_number])
            if score >= 0.78:
                ev.verification_status = VerificationStatus.VERIFIED
                verified_list.append(ev)
                continue
            if score >= 0.45:
                ev.verification_status = VerificationStatus.PARTIAL
                verified_list.append(ev)
                continue

        # Search all pages for best match
        best_page: int | None = None
        best_score = 0.0
        for p_num, p_text in page_map.items():
            s = _match_score(ev.passage, p_text)
            if s > best_score:
                best_score = s
                best_page = p_num

        if best_page is not None and best_score >= 0.78:
            ev.page_number = best_page
            ev.verification_status = VerificationStatus.VERIFIED
        elif best_page is not None and best_score >= 0.45:
            ev.page_number = best_page
            ev.verification_status = VerificationStatus.PARTIAL
        else:
            ev.verification_status = VerificationStatus.UNVERIFIED

        verified_list.append(ev)

    return verified_list
