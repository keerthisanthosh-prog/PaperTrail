"""6-stage hierarchical PDF analysis pipeline with token-budgeted synthesis, rate-limit recovery, and caching."""

import asyncio
import json
import logging
import time
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.models.analysis import (
    ChunkExtractionOutput,
    ReproducibilityAuditOutput,
    ReproducibilityCriterion,
    ReproducibilityStatus,
    SynthesisOutput,
)
from app.models.coercion import NOT_SPECIFIED
from app.models.paper import PaperStatus
from app.repositories import store
from app.services.ai_provider import AIProviderClient, AIProviderError
from app.services.chunker import DocumentChunk, build_chunks, estimate_tokens, identify_sections
from app.services.local_nlp import build_ml_distilled_digests
from app.services.methodology import verify_evidence_items
from app.services.pdf_extractor import PDFValidationError, ScannedPDFError, extract_pdf
from app.services.prompts import (
    CHUNK_EXTRACTION_SYSTEM,
    CHUNK_EXTRACTION_USER,
    REPRODUCIBILITY_SYSTEM,
    REPRODUCIBILITY_USER,
    SYNTHESIS_SYSTEM,
    SYNTHESIS_USER,
)

logger = logging.getLogger(__name__)

REQUIRED_REPRO_CRITERIA: list[tuple[str, str]] = [
    ("dataset_details", "Dataset details"),
    ("dataset_source_access", "Dataset source or access information"),
    ("preprocessing_steps", "Data preprocessing steps"),
    ("algorithm_configuration", "Algorithm configuration"),
    ("hyperparameters", "Hyperparameters"),
    ("training_procedure", "Training procedure"),
    ("experimental_environment", "Experimental environment"),
    ("evaluation_procedure", "Evaluation procedure"),
    ("baseline_configuration", "Baseline configuration"),
    ("source_code_availability", "Source code availability"),
]


def _normalize_reproducibility_criteria(audit: ReproducibilityAuditOutput) -> ReproducibilityAuditOutput:
    """Ensure all 10 required reproducibility criteria are present in canonical order."""
    by_key = {c.key.strip().lower(): c for c in audit.criteria}
    normalized: list[ReproducibilityCriterion] = []
    for key, label in REQUIRED_REPRO_CRITERIA:
        if key in by_key:
            item = by_key[key].model_copy()
            item.criterion = label
            normalized.append(item)
        else:
            normalized.append(
                ReproducibilityCriterion(
                    key=key,
                    criterion=label,
                    status=ReproducibilityStatus.NOT_SPECIFIED,
                    details=NOT_SPECIFIED,
                    evidence_passage="",
                    page_number=None,
                )
            )
    return ReproducibilityAuditOutput(criteria=normalized, summary_note=audit.summary_note)


def _compact_value(val: Any) -> Any:
    """Recursively strip empty strings/lists/dicts to minimize synthesis token overhead."""
    if isinstance(val, dict):
        cleaned = {}
        for k, v in val.items():
            cv = _compact_value(v)
            if cv not in (None, "", [], {}, NOT_SPECIFIED):
                cleaned[k] = cv
        return cleaned
    if isinstance(val, list):
        cleaned_list = [_compact_value(x) for x in val]
        return [x for x in cleaned_list if x not in (None, "", [], {}, NOT_SPECIFIED)]
    if isinstance(val, str):
        return val.strip()
    return val


def _batch_items_by_tokens(items: list[dict[str, Any]], max_tokens: int) -> list[list[dict[str, Any]]]:
    """Group intermediate JSON objects into batches that each fit within max_tokens."""
    batches: list[list[dict[str, Any]]] = []
    current_batch: list[dict[str, Any]] = []
    current_tokens = 0

    for item in items:
        compacted = _compact_value(item)
        item_tokens = estimate_tokens(json.dumps(compacted, separators=(",", ":")))
        if current_batch and current_tokens + item_tokens > max_tokens:
            batches.append(current_batch)
            current_batch = []
            current_tokens = 0
        current_batch.append(compacted)
        current_tokens += item_tokens

    if current_batch:
        batches.append(current_batch)
    return batches


async def run_paper_pipeline(paper_id: str, db_path: Path | None = None) -> None:
    """Execute the 6-stage analysis pipeline for an uploaded paper."""
    settings = get_settings()
    ai_client = AIProviderClient()
    total_start = time.perf_counter()

    paper = store.get_paper(paper_id, db_path=db_path)
    if not paper:
        logger.error("Pipeline aborted: paper %s not found.", paper_id)
        return

    file_path_str = store.get_paper_file_path(paper_id, db_path=db_path)
    if not file_path_str:
        store.update_paper_status(
            paper_id,
            status=PaperStatus.FAILED,
            processing_stage="Failed",
            error_message="Uploaded PDF file path is missing.",
            db_path=db_path,
        )
        return

    job = store.create_or_get_latest_job(paper_id, db_path=db_path)
    completed_stages = list(job.completed_stages)
    ai_requests = job.ai_requests_count
    extraction_ms = job.extraction_time_ms
    ai_ms = job.ai_time_ms
    base_prompt_tokens = job.prompt_tokens_used
    base_completion_tokens = job.completion_tokens_used
    base_total_tokens = job.total_tokens_used

    def report_ai_status(stage_msg: str) -> None:
        store.update_paper_status(
            paper_id,
            status=PaperStatus.ANALYSING,
            processing_stage=stage_msg,
            db_path=db_path,
        )
        store.update_job(
            job.id,
            current_stage=stage_msg,
            prompt_tokens_used=base_prompt_tokens + ai_client.usage.prompt_tokens,
            completion_tokens_used=base_completion_tokens + ai_client.usage.completion_tokens,
            total_tokens_used=base_total_tokens + ai_client.usage.total_tokens,
            db_path=db_path,
        )

    def sync_token_counts() -> None:
        store.update_job(
            job.id,
            ai_requests_count=ai_requests,
            prompt_tokens_used=base_prompt_tokens + ai_client.usage.prompt_tokens,
            completion_tokens_used=base_completion_tokens + ai_client.usage.completion_tokens,
            total_tokens_used=base_total_tokens + ai_client.usage.total_tokens,
            db_path=db_path,
        )

    try:
        # ------------------------------------------------------------------
        # Stage 1: PDF Extraction (or recover from DB)
        # ------------------------------------------------------------------
        pages = store.get_paper_pages(paper_id, db_path=db_path)
        if "extraction" not in completed_stages or not pages:
            store.update_paper_status(
                paper_id,
                status=PaperStatus.EXTRACTING,
                processing_stage="Extracting PDF",
                error_message="",
                db_path=db_path,
            )
            store.update_job(
                job.id,
                status="running",
                current_stage="Extracting PDF",
                error_message="",
                db_path=db_path,
            )

            t0 = time.perf_counter()
            ext_result = await asyncio.to_thread(extract_pdf, Path(file_path_str), paper.filename)
            extraction_ms = int((time.perf_counter() - t0) * 1000)

            store.save_paper_pages(paper_id, ext_result.pages, db_path=db_path)
            pages = ext_result.pages
            completed_stages.append("extraction")
            store.update_paper_status(
                paper_id,
                status=PaperStatus.EXTRACTING,
                processing_stage="Extracting PDF",
                page_count=ext_result.page_count,
                title=ext_result.title_candidate,
                is_scanned=ext_result.is_scanned,
                db_path=db_path,
            )
            store.update_job(
                job.id,
                completed_stages=completed_stages,
                extraction_time_ms=extraction_ms,
                db_path=db_path,
            )

        # Analysis cache check by SHA-256 hash
        cached_paper_id = store.find_completed_paper_by_hash(
            paper.file_hash, exclude_paper_id=paper_id, db_path=db_path
        )
        if cached_paper_id:
            cached_profile = store.get_methodology_profile(cached_paper_id, db_path=db_path)
            cached_audit = store.get_reproducibility_audit(cached_paper_id, db_path=db_path)
            if cached_profile and cached_audit:
                cloned_evidence = [
                    item.model_copy(update={"id": ""}) for item in cached_profile.evidence
                ]
                store.save_methodology_profile(
                    paper_id,
                    cached_profile.overview,
                    cached_profile.methodology,
                    cached_profile.evaluation,
                    cached_profile.limitations,
                    cloned_evidence,
                    cached_profile.ai_provider,
                    cached_profile.ai_model,
                    db_path=db_path,
                )
                store.save_reproducibility_audit(paper_id, cached_audit, db_path=db_path)
                total_ms = int((time.perf_counter() - total_start) * 1000)
                store.update_job(
                    job.id,
                    status="completed",
                    current_stage="Completed (cached)",
                    completed_stages=[
                        "extraction",
                        "sectioning",
                        "chunk_analysis",
                        "synthesis",
                        "validation",
                        "persistence",
                    ],
                    total_time_ms=total_ms,
                    db_path=db_path,
                )
                store.update_paper_status(
                    paper_id,
                    status=PaperStatus.COMPLETED,
                    processing_stage="Completed",
                    db_path=db_path,
                )
                return

        # ------------------------------------------------------------------
        # Stage 2: Section Identification
        # ------------------------------------------------------------------
        sections = store.get_paper_sections(paper_id, db_path=db_path)
        if "sectioning" not in completed_stages or not sections:
            store.update_paper_status(
                paper_id,
                status=PaperStatus.ANALYSING,
                processing_stage="Identifying sections",
                db_path=db_path,
            )
            store.update_job(job.id, status="running", current_stage="Identifying sections", db_path=db_path)
            sections = identify_sections(pages)
            store.save_paper_sections(paper_id, sections, db_path=db_path)
            completed_stages.append("sectioning")
            store.update_job(job.id, completed_stages=completed_stages, db_path=db_path)

        # Local ML (TF-IDF + deduplication) distillation into a single high-signal digest (<= 1650 tokens)
        digests = build_ml_distilled_digests(
            sections,
            pages,
            max_tokens_per_digest=1650,
            max_total_tokens=1650,
        )
        if not digests:
            fallback_chunks = build_chunks(sections)
            digests = [
                {
                    "digest_index": c.chunk_index,
                    "start_page": c.start_page,
                    "end_page": c.end_page,
                    "text": c.text,
                    "estimated_tokens": c.estimated_tokens,
                }
                for c in fallback_chunks
            ]
        if not digests:
            raise PDFValidationError("No analysable content sections could be extracted from this PDF.")

        # ------------------------------------------------------------------
        # Stage 3 & 4: Fast 1-Pass Synthesis (small/medium papers) OR Multi-Digest Analysis
        # ------------------------------------------------------------------
        refreshed_paper = store.get_paper(paper_id, db_path=db_path)
        paper_title = refreshed_paper.title if refreshed_paper else paper.title
        ai_t0 = time.perf_counter()

        if len(digests) == 1:
            # Fast hybrid path: 1 ML-distilled digest -> 1 Synthesis call + 1 Audit call (2 AI calls total)
            existing_batches = store.get_synthesis_batches(paper_id, db_path=db_path)
            store.update_job(
                job.id,
                status="running",
                current_stage="Synthesizing methodology (ML-distilled)",
                chunks_total=2,
                chunks_completed=1 if 0 in existing_batches else 0,
                db_path=db_path,
            )
            if 0 in existing_batches:
                synthesis = SynthesisOutput.model_validate(existing_batches[0])
            else:
                report_ai_status("Synthesizing methodology profile")
                synthesis_prompt = SYNTHESIS_USER.format(
                    paper_title=paper_title,
                    chunks_json=digests[0]["text"],
                )
                synthesis = await ai_client.generate_structured(
                    SYNTHESIS_SYSTEM,
                    synthesis_prompt,
                    SynthesisOutput,
                    on_status=report_ai_status,
                )
                ai_requests += 1
                store.save_synthesis_batch(paper_id, 0, synthesis.model_dump(mode="json"), db_path=db_path)
                store.update_job(job.id, chunks_completed=1, db_path=db_path)
                sync_token_counts()
        else:
            existing_chunks = store.get_chunk_extractions(paper_id, db_path=db_path)
            store.update_job(
                job.id,
                status="running",
                current_stage=f"Analysing distilled sections ({len(existing_chunks)}/{len(digests)})",
                chunks_total=len(digests),
                chunks_completed=len(existing_chunks),
                db_path=db_path,
            )

            semaphore = asyncio.Semaphore(max(1, settings.ai_max_concurrency))
            for d in digests:
                d_idx = d["digest_index"]
                if d_idx in existing_chunks:
                    continue

                async with semaphore:
                    stage_label = f"Analysing section digest {len(existing_chunks) + 1}/{len(digests)}"
                    report_ai_status(stage_label)
                    user_prompt = CHUNK_EXTRACTION_USER.format(
                        section_heading=f"Distilled Sections (Pages {d['start_page']}-{d['end_page']})",
                        start_page=d["start_page"],
                        end_page=d["end_page"],
                        chunk_text=d["text"],
                    )
                    extracted = await ai_client.generate_structured(
                        CHUNK_EXTRACTION_SYSTEM,
                        user_prompt,
                        ChunkExtractionOutput,
                        on_status=report_ai_status,
                    )
                    ai_requests += 1
                    data_dict = extracted.model_dump(mode="json")
                    store.save_chunk_extraction(
                        paper_id,
                        d_idx,
                        f"Pages {d['start_page']}-{d['end_page']}",
                        d["start_page"],
                        d["end_page"],
                        data_dict,
                        db_path=db_path,
                    )
                    existing_chunks[d_idx] = data_dict
                    store.update_job(
                        job.id,
                        chunks_completed=len(existing_chunks),
                        db_path=db_path,
                    )
                    sync_token_counts()

            if "chunk_analysis" not in completed_stages:
                completed_stages.append("chunk_analysis")
                store.update_job(job.id, completed_stages=completed_stages, db_path=db_path)

            ordered_chunks = [existing_chunks[i] for i in sorted(existing_chunks.keys())]
            batches = _batch_items_by_tokens(ordered_chunks, settings.synthesis_max_input_tokens)
            existing_batches = store.get_synthesis_batches(paper_id, db_path=db_path)

            if len(batches) == 1:
                report_ai_status("Synthesizing methodology profile")
                synthesis_prompt = SYNTHESIS_USER.format(
                    paper_title=paper_title,
                    chunks_json=json.dumps(batches[0], separators=(",", ":")),
                )
                synthesis = await ai_client.generate_structured(
                    SYNTHESIS_SYSTEM,
                    synthesis_prompt,
                    SynthesisOutput,
                    on_status=report_ai_status,
                )
                ai_requests += 1
                sync_token_counts()
            else:
                intermediate_profiles: list[dict[str, Any]] = []
                for b_idx, batch in enumerate(batches):
                    if b_idx in existing_batches:
                        intermediate_profiles.append(existing_batches[b_idx])
                        continue
                    report_ai_status(f"Synthesizing batch {b_idx + 1}/{len(batches)}")
                    batch_prompt = SYNTHESIS_USER.format(
                        paper_title=paper_title,
                        chunks_json=json.dumps(batch, separators=(",", ":")),
                    )
                    batch_out = await ai_client.generate_structured(
                        SYNTHESIS_SYSTEM,
                        batch_prompt,
                        SynthesisOutput,
                        on_status=report_ai_status,
                    )
                    ai_requests += 1
                    b_dict = batch_out.model_dump(mode="json")
                    store.save_synthesis_batch(paper_id, b_idx, b_dict, db_path=db_path)
                    intermediate_profiles.append(b_dict)
                    sync_token_counts()

                def _compact_profile_for_merge(prof: dict[str, Any]) -> dict[str, Any]:
                    cp = _compact_value(prof)
                    if isinstance(cp, dict) and isinstance(cp.get("evidence"), list):
                        cp["evidence"] = cp["evidence"][:4]
                    return cp

                current_profiles = [_compact_profile_for_merge(p) for p in intermediate_profiles]
                while len(current_profiles) > 1:
                    merge_batches = _batch_items_by_tokens(
                        current_profiles, settings.synthesis_max_input_tokens
                    )
                    if len(merge_batches) == len(current_profiles) and len(current_profiles) >= 2:
                        merge_batches = [
                            current_profiles[i : i + 2] for i in range(0, len(current_profiles), 2)
                        ]

                    next_level: list[dict[str, Any]] = []
                    for m_idx, mb in enumerate(merge_batches):
                        if len(mb) == 1:
                            next_level.append(mb[0])
                            continue
                        report_ai_status(f"Merging synthesis ({m_idx + 1}/{len(merge_batches)})")
                        m_prompt = SYNTHESIS_USER.format(
                            paper_title=paper_title,
                            chunks_json=json.dumps(mb, separators=(",", ":")),
                        )
                        m_out = await ai_client.generate_structured(
                            SYNTHESIS_SYSTEM, m_prompt, SynthesisOutput, on_status=report_ai_status
                        )
                        ai_requests += 1
                        next_level.append(_compact_profile_for_merge(m_out.model_dump(mode="json")))
                        sync_token_counts()
                    current_profiles = next_level

                synthesis = SynthesisOutput.model_validate(current_profiles[0])

        if synthesis.paper_title and len(synthesis.paper_title) > 5:
            paper_title = synthesis.paper_title

        # Reproducibility audit over compact synthesized profile (bounded tokens)
        report_ai_status("Auditing reproducibility documentation")
        compact_profile_for_audit = _compact_value(
            {
                "overview": synthesis.overview.model_dump(mode="json"),
                "methodology": synthesis.methodology.model_dump(mode="json"),
                "evaluation": synthesis.evaluation.model_dump(mode="json"),
                "limitations": synthesis.limitations.model_dump(mode="json"),
                "evidence": [ev.model_dump(mode="json") for ev in synthesis.evidence[:8]],
            }
        )
        repro_prompt = REPRODUCIBILITY_USER.format(
            paper_title=paper_title,
            profile_json=json.dumps(compact_profile_for_audit, separators=(",", ":")),
        )
        repro_raw = await ai_client.generate_structured(
            REPRODUCIBILITY_SYSTEM,
            repro_prompt,
            ReproducibilityAuditOutput,
            on_status=report_ai_status,
        )
        ai_requests += 1
        repro_audit = _normalize_reproducibility_criteria(repro_raw)
        if len(digests) == 1:
            store.update_job(job.id, chunks_completed=2, db_path=db_path)
        sync_token_counts()

        ai_ms += int((time.perf_counter() - ai_t0) * 1000)
        if "synthesis" not in completed_stages:
            completed_stages.append("synthesis")
            store.update_job(
                job.id,
                completed_stages=completed_stages,
                ai_time_ms=ai_ms,
                db_path=db_path,
            )

        # ------------------------------------------------------------------
        # Stage 5: Evidence Validation
        # ------------------------------------------------------------------
        report_ai_status("Validating evidence")
        store.update_paper_status(
            paper_id,
            status=PaperStatus.ANALYSING,
            processing_stage="Validating evidence",
            title=paper_title,
            db_path=db_path,
        )
        verified_evidence = verify_evidence_items(synthesis.evidence, pages)
        if "validation" not in completed_stages:
            completed_stages.append("validation")
            store.update_job(job.id, completed_stages=completed_stages, db_path=db_path)

        # ------------------------------------------------------------------
        # Stage 6: Persistence
        # ------------------------------------------------------------------
        store.update_job(job.id, current_stage="Saving results", db_path=db_path)
        store.save_methodology_profile(
            paper_id=paper_id,
            overview=synthesis.overview,
            methodology=synthesis.methodology,
            evaluation=synthesis.evaluation,
            limitations=synthesis.limitations,
            evidence=verified_evidence,
            ai_provider=ai_client.provider_name,
            ai_model=ai_client.model_name,
            db_path=db_path,
        )
        store.save_reproducibility_audit(paper_id=paper_id, audit=repro_audit, db_path=db_path)

        completed_stages.append("persistence")
        total_ms = int((time.perf_counter() - total_start) * 1000)
        store.update_job(
            job.id,
            status="completed",
            current_stage="Completed",
            completed_stages=completed_stages,
            ai_requests_count=ai_requests,
            prompt_tokens_used=base_prompt_tokens + ai_client.usage.prompt_tokens,
            completion_tokens_used=base_completion_tokens + ai_client.usage.completion_tokens,
            total_tokens_used=base_total_tokens + ai_client.usage.total_tokens,
            ai_time_ms=ai_ms,
            total_time_ms=total_ms,
            error_message="",
            db_path=db_path,
        )
        store.update_paper_status(
            paper_id,
            status=PaperStatus.COMPLETED,
            processing_stage="Completed",
            error_message="",
            title=paper_title,
            db_path=db_path,
        )

    except ScannedPDFError as exc:
        logger.warning("Scanned PDF detected for paper %s: %s", paper_id, exc)
        store.update_paper_status(
            paper_id,
            status=PaperStatus.FAILED,
            processing_stage="Failed (OCR required)",
            error_message=str(exc),
            is_scanned=True,
            db_path=db_path,
        )
        store.update_job(
            job.id,
            status="failed",
            current_stage="Failed (OCR required)",
            completed_stages=completed_stages,
            error_message=str(exc),
            total_time_ms=int((time.perf_counter() - total_start) * 1000),
            db_path=db_path,
        )
    except (PDFValidationError, AIProviderError) as exc:
        logger.error("Pipeline failed for paper %s: %s", paper_id, exc)
        sync_token_counts()
        store.update_paper_status(
            paper_id,
            status=PaperStatus.FAILED,
            processing_stage="Failed",
            error_message=str(exc),
            db_path=db_path,
        )
        store.update_job(
            job.id,
            status="failed",
            current_stage="Failed",
            completed_stages=completed_stages,
            ai_requests_count=ai_requests,
            ai_time_ms=ai_ms,
            error_message=str(exc),
            total_time_ms=int((time.perf_counter() - total_start) * 1000),
            db_path=db_path,
        )
    except Exception as exc:
        logger.exception("Unexpected pipeline error for paper %s", paper_id)
        safe_msg = f"Unexpected processing error: {type(exc).__name__}. Please retry or check server logs."
        store.update_paper_status(
            paper_id,
            status=PaperStatus.FAILED,
            processing_stage="Failed",
            error_message=safe_msg,
            db_path=db_path,
        )
        store.update_job(
            job.id,
            status="failed",
            current_stage="Failed",
            completed_stages=completed_stages,
            error_message=safe_msg,
            total_time_ms=int((time.perf_counter() - total_start) * 1000),
            db_path=db_path,
        )
