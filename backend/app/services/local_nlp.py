"""Local ML/NLP (TF-IDF + MMR deduplication) relevance ranking for up to 50+ page PDFs.

Runs locally on CPU in milliseconds using NumPy with zero API tokens,
distilling full academic PDFs (5 to 50+ pages) into a single high-signal,
page-tagged digest (~1,400-1,700 tokens) for fast, rate-limit-free LLM synthesis.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass

import numpy as np

from app.models.paper import PaperPage, PaperSection
from app.services.chunker import SKIP_FOR_AI_SECTIONS, estimate_tokens

METHODOLOGY_QUERIES: dict[str, str] = {
    "overview": (
        "problem objective contribution propose investigate study goal address novel "
        "domain task motivation research question"
    ),
    "methodology": (
        "method methodology architecture model algorithm framework pipeline training "
        "dataset corpus samples records features preprocessing tokenization normalization "
        "augmentation split cross-validation hyperparameters learning rate epochs batch "
        "optimizer layers neural network classifier"
    ),
    "evaluation": (
        "evaluate evaluation experiment experimental setup baseline benchmark compare "
        "comparison metric accuracy precision recall f1 auc roc rmse mae bleu rouge "
        "results performance achieves table"
    ),
    "limitations": (
        "limitation limitations threat validity future work restrict constraint "
        "drawback bias challenge assumption generalize"
    ),
    "reproducibility": (
        "github gitlab huggingface zenodo repository code available publicly released "
        "gpu cpu hardware pytorch tensorflow seed hyperparameter configuration"
    ),
}

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_+-]{2,}")


def _tokenize(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN_RE.findall(text)]


@dataclass
class ScoredSentence:
    page_number: int
    section_heading: str
    sentence_index: int
    text: str
    token_set: frozenset[str]
    score: float
    tokens: int


def _split_into_page_sentences(
    sections: list[PaperSection], pages: list[PaperPage]
) -> list[ScoredSentence]:
    """Extract clean sentences with exact page numbers and section headings."""
    results: list[ScoredSentence] = []
    global_idx = 0

    if sections:
        for sec in sections:
            heading_norm = re.sub(r"^\d+(?:\.\d+)*\s*[.:]?\s*", "", sec.heading).strip().lower()
            if heading_norm in SKIP_FOR_AI_SECTIONS:
                continue

            current_page = sec.start_page
            parts = re.split(r"(\[Page \d+\])", sec.content)
            for part in parts:
                m = re.match(r"^\[Page (\d+)\]$", part.strip())
                if m:
                    current_page = int(m.group(1))
                    continue
                for para in re.split(r"\n\s*\n", part):
                    para_clean = " ".join(para.split()).strip()
                    if len(para_clean) < 25:
                        continue
                    for sent in re.split(r"(?<=[.!?])\s+", para_clean):
                        s = sent.strip()
                        if len(s) < 20:
                            continue
                        toks = _tokenize(s)
                        results.append(
                            ScoredSentence(
                                page_number=current_page,
                                section_heading=sec.heading,
                                sentence_index=global_idx,
                                text=s,
                                token_set=frozenset(toks),
                                score=0.0,
                                tokens=estimate_tokens(s),
                            )
                        )
                        global_idx += 1

    if not results and pages:
        for p in pages:
            for sent in re.split(r"(?<=[.!?])\s+", " ".join(p.text_content.split())):
                s = sent.strip()
                if len(s) >= 20:
                    toks = _tokenize(s)
                    results.append(
                        ScoredSentence(
                            page_number=p.page_number,
                            section_heading="Document",
                            sentence_index=global_idx,
                            text=s,
                            token_set=frozenset(toks),
                            score=0.0,
                            tokens=estimate_tokens(s),
                        )
                    )
                    global_idx += 1

    return results


def _score_sentences_tfidf(sentences: list[ScoredSentence]) -> None:
    """Compute TF-IDF cosine + section-priority scores across all methodology dimensions."""
    if not sentences:
        return

    docs_tokens = [_tokenize(s.text + " " + s.section_heading) for s in sentences]
    n_docs = len(docs_tokens)

    df: Counter[str] = Counter()
    for toks in docs_tokens:
        df.update(set(toks))

    vocab = {term: idx for idx, term in enumerate(df.keys())}
    if not vocab:
        return

    idf = np.zeros(len(vocab), dtype=np.float32)
    for term, idx in vocab.items():
        idf[idx] = math.log((n_docs + 1.0) / (df[term] + 1.0)) + 1.0

    query_vecs: list[np.ndarray] = []
    for q_text in METHODOLOGY_QUERIES.values():
        q_vec = np.zeros(len(vocab), dtype=np.float32)
        q_counts = Counter(_tokenize(q_text))
        for term, cnt in q_counts.items():
            if term in vocab:
                q_vec[vocab[term]] = (1.0 + math.log(cnt)) * idf[vocab[term]]
        norm = float(np.linalg.norm(q_vec))
        if norm > 0:
            q_vec /= norm
        query_vecs.append(q_vec)

    query_matrix = np.stack(query_vecs, axis=0)

    high_value_headings = (
        "abstract",
        "method",
        "experiment",
        "evaluation",
        "result",
        "limitation",
        "conclusion",
        "setup",
        "dataset",
    )

    for s, toks in zip(sentences, docs_tokens):
        if not toks:
            continue
        counts = Counter(toks)
        d_vec = np.zeros(len(vocab), dtype=np.float32)
        for term, cnt in counts.items():
            idx = vocab.get(term)
            if idx is not None:
                d_vec[idx] = (1.0 + math.log(cnt)) * idf[idx]
        d_norm = float(np.linalg.norm(d_vec))
        if d_norm > 0:
            d_vec /= d_norm
            sims = query_matrix @ d_vec
            base_score = float(np.max(sims)) + 0.35 * float(np.mean(sims))
        else:
            base_score = 0.0

        h_low = s.section_heading.lower()
        heading_boost = 0.18 if any(k in h_low for k in high_value_headings) else 0.0
        has_numbers = 0.06 if re.search(r"\b\d+(?:\.\d+)?%?\b", s.text) else 0.0
        has_url = 0.25 if re.search(r"https?://|github\.com", s.text, re.I) else 0.0

        s.score = base_score + heading_boost + has_numbers + has_url


def _is_near_duplicate(candidate: ScoredSentence, chosen: list[ScoredSentence], threshold: float = 0.72) -> bool:
    """Jaccard similarity check to avoid repeating near-identical sentences across long PDFs."""
    if not candidate.token_set:
        return True
    for c in chosen:
        inter = len(candidate.token_set & c.token_set)
        if inter == 0:
            continue
        union = len(candidate.token_set | c.token_set)
        if union > 0 and (inter / union) >= threshold:
            return True
    return False


def build_ml_distilled_digests(
    sections: list[PaperSection],
    pages: list[PaperPage],
    max_tokens_per_digest: int = 1650,
    max_total_tokens: int = 1650,
) -> list[dict]:
    """Distill a 5-to-50+ page PDF into a compact, non-redundant, page-tagged digest using TF-IDF + MMR deduplication."""
    sentences = _split_into_page_sentences(sections, pages)
    if not sentences:
        return []

    total_doc_tokens = sum(s.tokens for s in sentences)
    if total_doc_tokens <= max_total_tokens:
        selected = sentences
    else:
        _score_sentences_tfidf(sentences)

        # Group by normalized section family so we cover every major part of a 50-page paper
        by_section: dict[str, list[ScoredSentence]] = {}
        for s in sentences:
            by_section.setdefault(s.section_heading, []).append(s)

        chosen: list[ScoredSentence] = []
        selected_indices: set[int] = set()
        used_tokens = 0
        budget = max_total_tokens

        # 1. Pick the single highest-scoring non-duplicate sentence per section
        for sec_sents in by_section.values():
            for cand in sorted(sec_sents, key=lambda x: x.score, reverse=True):
                if _is_near_duplicate(cand, chosen):
                    continue
                if used_tokens + cand.tokens <= budget:
                    chosen.append(cand)
                    selected_indices.add(cand.sentence_index)
                    used_tokens += cand.tokens
                break

        # 2. Fill remaining token budget globally by highest TF-IDF relevance (with deduplication)
        for cand in sorted(sentences, key=lambda x: x.score, reverse=True):
            if cand.sentence_index in selected_indices:
                continue
            if used_tokens + cand.tokens > budget:
                continue
            if _is_near_duplicate(cand, chosen):
                continue
            chosen.append(cand)
            selected_indices.add(cand.sentence_index)
            used_tokens += cand.tokens

        selected = sorted(chosen, key=lambda x: x.sentence_index)

    digests: list[dict] = []
    cur_lines: list[str] = []
    cur_tokens = 0
    cur_start = selected[0].page_number
    cur_end = selected[0].page_number
    last_heading = ""
    last_page = -1

    def flush_digest() -> None:
        if not cur_lines:
            return
        text = "\n".join(cur_lines).strip()
        digests.append(
            {
                "digest_index": len(digests),
                "start_page": cur_start,
                "end_page": cur_end,
                "text": text,
                "estimated_tokens": estimate_tokens(text),
            }
        )

    for s in selected:
        prefix = ""
        if s.section_heading != last_heading:
            prefix += f"\n### {s.section_heading}\n"
            last_heading = s.section_heading
            last_page = -1
        if s.page_number != last_page:
            prefix += f"[Page {s.page_number}] "
            last_page = s.page_number

        entry = f"{prefix}{s.text}"
        entry_tokens = estimate_tokens(entry)

        if cur_lines and cur_tokens + entry_tokens > max_tokens_per_digest:
            flush_digest()
            cur_lines = []
            cur_tokens = 0
            cur_start = s.page_number
            cur_end = s.page_number
            entry = f"### {s.section_heading}\n[Page {s.page_number}] {s.text}"
            entry_tokens = estimate_tokens(entry)

        cur_lines.append(entry)
        cur_tokens += entry_tokens
        cur_end = max(cur_end, s.page_number)

    flush_digest()
    return digests
