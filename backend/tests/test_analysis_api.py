"""End-to-end API tests covering upload, pipeline, retry, evidence, comparison, gaps, audit, reports, and persistence."""

import json
from pathlib import Path
from fastapi.testclient import TestClient
import pytest

from app.main import create_app
from app.services.ai_provider import AIProviderClient
from tests.conftest import create_academic_pdf, create_scanned_pdf


def _mock_ai_router(system_prompt: str, user_prompt: str) -> str:
    if "Section:" in user_prompt and "TEXT:" in user_prompt:
        return json.dumps(
            {
                "paper_title_candidate": "AST-GNN Defect Prediction",
                "overview_clues": {"research_domain": "Software Engineering"},
                "methodology_clues": {"dataset_name": "PROMISE"},
                "evaluation_clues": {"evaluation_metrics": ["F1-score", "AUC-ROC"]},
                "limitations_clues": ["Restricted to Java repositories"],
                "future_work_clues": ["Extend to Python and C++"],
                "evidence_items": [
                    {
                        "section_category": "methodology",
                        "claim": "Uses AST-GNN and SMOTE oversampling on PROMISE dataset.",
                        "page_number": 3,
                        "passage": "We propose AST-GNN, a two-stage graph attention network",
                        "source_type": "author_stated",
                    }
                ],
            }
        )
    if "Synthesize the following chunk extractions" in user_prompt:
        return json.dumps(
            {
                "paper_title": "AST-GNN Defect Prediction",
                "overview": {
                    "research_problem": "Static metrics miss structural dependencies.",
                    "research_objective": "Predict defect-prone Java classes.",
                    "main_contribution": "Two-stage graph attention network on ASTs and CFGs.",
                    "research_domain": "Software Engineering",
                },
                "methodology": {
                    "research_design": "Empirical benchmark evaluation",
                    "proposed_methodology": "AST-GNN with SMOTE oversampling",
                    "algorithms_or_techniques": ["Graph Attention Network", "SMOTE"],
                    "dataset_name": "PROMISE",
                    "dataset_source": "Zenodo benchmark archive",
                    "dataset_size": "12,400 Java classes",
                    "preprocessing_techniques": ["Comment stripping", "Token normalization"],
                    "experimental_setup": "RTX 3090, PyTorch 2.1, 5-fold CV",
                },
                "evaluation": {
                    "evaluation_metrics": ["F1-score", "AUC-ROC", "MCC"],
                    "baseline_methods": ["Random Forest", "XGBoost", "CodeBERT"],
                    "experimental_results": "0.84 F1 and 0.89 AUC-ROC",
                    "performance_observations": "Outperforms static-metric baselines.",
                },
                "limitations": {
                    "author_stated_limitations": ["Restricted to Java repositories"],
                    "future_directions_by_authors": ["Extend to C++ and Python"],
                    "ai_inferred_observations": ["No statistical significance test reported"],
                },
                "evidence": [
                    {
                        "section_category": "methodology",
                        "claim": "Uses PROMISE dataset with 12,400 Java classes.",
                        "page_number": 3,
                        "passage": "The dataset consists of 12,400 Java classes from the PROMISE repository",
                        "source_type": "author_stated",
                    },
                    {
                        "section_category": "evaluation",
                        "claim": "Fabricated claim test.",
                        "page_number": 1,
                        "passage": "Nonexistent sentence that is not in the PDF at all.",
                        "source_type": "author_stated",
                    },
                ],
            }
        )
    if "Audit reproducibility documentation" in user_prompt:
        return json.dumps(
            {
                "criteria": [
                    {
                        "key": "dataset_details",
                        "criterion": "Dataset details",
                        "status": "available",
                        "details": "12,400 Java classes specified.",
                        "evidence_passage": "The dataset consists of 12,400 Java classes",
                        "page_number": 3,
                    },
                    {
                        "key": "source_code_availability",
                        "criterion": "Source code availability",
                        "status": "not_specified",
                        "details": "Source code not yet publicly released.",
                        "evidence_passage": "source code for the preprocessing pipeline is not yet publicly released",
                        "page_number": 6,
                    },
                ],
                "summary_note": "Evaluates documentation completeness only, not scientific validity.",
            }
        )
    if "Compare the following" in user_prompt:
        return json.dumps(
            {
                "papers": [
                    {
                        "paper_id": "p1",
                        "paper_title": "Paper 1",
                        "research_objective": "Defect prediction",
                        "research_methodology": "AST-GNN",
                        "algorithms": ["GAT"],
                        "datasets": "PROMISE",
                        "dataset_sizes": "12,400",
                        "preprocessing_techniques": ["SMOTE"],
                        "experimental_conditions": "5-fold CV",
                        "evaluation_metrics": ["F1-score"],
                        "baseline_methods": ["XGBoost"],
                        "results": "0.84 F1",
                        "author_stated_limitations": ["Java only"],
                    },
                    {
                        "paper_id": "p2",
                        "paper_title": "Paper 2",
                        "research_objective": "Defect prediction",
                        "research_methodology": "Transformer",
                        "algorithms": ["CodeBERT"],
                        "datasets": "Defects4J",
                        "dataset_sizes": "8,000",
                        "preprocessing_techniques": ["BPE"],
                        "experimental_conditions": "80/20 split",
                        "evaluation_metrics": ["Accuracy"],
                        "baseline_methods": ["SVM"],
                        "results": "88% Acc",
                        "author_stated_limitations": ["Small dataset"],
                    },
                ],
                "comparability": {
                    "overall_label": "not_directly_comparable",
                    "explanation": "Different datasets (PROMISE vs Defects4J), splits, and metrics.",
                    "incompatibility_reasons": ["Different datasets", "Different evaluation metrics"],
                    "shared_conditions": ["Java defect prediction domain"],
                    "methodological_differences": ["Graph vs Sequence modeling"],
                    "ranking_warning": "Cannot rank papers directly across different settings.",
                },
                "key_similarities": ["Both target Java defect prediction"],
                "key_differences": ["Different architectures and datasets"],
            }
        )
    if "discover cross-paper patterns" in user_prompt:
        return json.dumps(
            {
                "repeated_limitations": ["Single-language evaluation (Java only)"],
                "commonly_used_datasets": ["PROMISE"],
                "frequently_used_algorithms": ["Graph Attention Networks"],
                "underexplored_approaches": ["Cross-language transfer learning"],
                "missing_or_limited_evaluations": ["Statistical significance testing"],
                "methodological_differences": ["5-fold CV vs single holdout split"],
                "gaps": [
                    {
                        "title": "Cross-language generalization gap",
                        "category": "repeated_limitation",
                        "classification": "evidence_supported",
                        "description": "Both studies restrict evaluation to Java.",
                        "why_opportunity": "Enables cross-language defect prediction benchmarks.",
                        "supporting_papers": ["AST-GNN Defect Prediction"],
                        "evidence_refs": [
                            {
                                "paper_id": "p1",
                                "paper_title": "AST-GNN Defect Prediction",
                                "page_number": 6,
                                "passage": "restricted to Java repositories",
                            }
                        ],
                    },
                    {
                        "title": "Unified benchmark protocol",
                        "category": "research_direction",
                        "classification": "ai_suggested",
                        "description": "Standardize temporal splits across PROMISE and Defects4J.",
                        "why_opportunity": "Enables fair cross-paper comparison.",
                        "supporting_papers": [],
                        "evidence_refs": [],
                    },
                ],
            }
        )
    return "{}"


def test_full_end_to_end_workflow(temp_env: Path, monkeypatch: pytest.MonkeyPatch):
    async def fake_call(self, system_prompt: str, user_prompt: str) -> str:
        return _mock_ai_router(system_prompt, user_prompt)

    monkeypatch.setattr(AIProviderClient, "_call_provider", fake_call)

    pdf1 = create_academic_pdf(temp_env / "p1.pdf", "AST-GNN Defect Prediction", num_pages=6)
    pdf2 = create_academic_pdf(temp_env / "p2.pdf", "Transformer Defect Prediction", num_pages=6)
    scanned = create_scanned_pdf(temp_env / "scanned.pdf")

    app = create_app()
    with TestClient(app) as client:
        # 1. Health check
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["ai_configured"] is True

        # 2. Reject invalid file
        bad = client.post(
            "/api/papers/upload",
            files={"files": ("bad.txt", b"hello", "text/plain")},
        )
        assert bad.status_code == 400

        # 3. Upload 2 valid PDFs + 1 scanned PDF
        with pdf1.open("rb") as f1, pdf2.open("rb") as f2, scanned.open("rb") as fs:
            up = client.post(
                "/api/papers/upload",
                files=[
                    ("files", ("p1.pdf", f1, "application/pdf")),
                    ("files", ("p2.pdf", f2, "application/pdf")),
                    ("files", ("scanned.pdf", fs, "application/pdf")),
                ],
            )
        assert up.status_code == 200
        papers = up.json()["papers"]
        assert len(papers) == 3

        # 4. Verify library listing & statuses
        lib = client.get("/api/papers").json()
        by_name = {p["filename"]: p for p in lib}
        assert by_name["p1.pdf"]["status"] == "completed"
        assert by_name["p2.pdf"]["status"] == "completed"
        assert by_name["scanned.pdf"]["status"] == "failed"
        assert "OCR" in by_name["scanned.pdf"]["error_message"]

        p1_id = by_name["p1.pdf"]["id"]
        p2_id = by_name["p2.pdf"]["id"]

        # 5. Inspect Methodology Profile & Evidence Verification
        prof = client.get(f"/api/papers/{p1_id}/profile").json()
        assert prof["methodology"]["dataset_name"] == "PROMISE"
        ev_statuses = {e["claim"]: e["verification_status"] for e in prof["evidence"]}
        assert ev_statuses["Uses PROMISE dataset with 12,400 Java classes."] == "verified"
        assert ev_statuses["Fabricated claim test."] == "unverified"

        # 6. Inspect Reproducibility Audit (10 criteria normalized)
        audit = client.get(f"/api/papers/{p1_id}/reproducibility").json()
        assert len(audit["criteria"]) == 10

        # 7. Cross-paper Comparison
        comp = client.post("/api/comparisons", json={"paper_ids": [p1_id, p2_id]})
        assert comp.status_code == 200
        comp_data = comp.json()
        assert comp_data["comparability"]["overall_label"] == "not_directly_comparable"

        # 8. Research Gap Analysis
        gaps = client.post("/api/gaps", json={"paper_ids": [p1_id, p2_id]})
        assert gaps.status_code == 200
        gap_data = gaps.json()
        assert any(g["classification"] == "evidence_supported" for g in gap_data["gaps"])
        assert any(g["classification"] == "ai_suggested" for g in gap_data["gaps"])

        # 9. Report Generation & Markdown/PDF Export
        rep = client.post(
            "/api/reports",
            json={
                "title": "Academic Methodology Audit Report",
                "paper_ids": [p1_id, p2_id],
                "comparison_id": comp_data["id"],
                "gap_analysis_id": gap_data["id"],
                "include_methodology": True,
                "include_reproducibility": True,
                "include_evidence": True,
            },
        )
        assert rep.status_code == 200
        rep_id = rep.json()["id"]

        md_dl = client.get(f"/api/reports/{rep_id}/download?format=markdown")
        assert md_dl.status_code == 200
        assert "Academic Methodology Audit Report" in md_dl.text

        pdf_dl = client.get(f"/api/reports/{rep_id}/download?format=pdf")
        assert pdf_dl.status_code == 200
        assert pdf_dl.content.startswith(b"%PDF-")

        # 10. Delete scanned paper
        del_res = client.delete(f"/api/papers/{by_name['scanned.pdf']['id']}")
        assert del_res.status_code == 200

    # 11. Verify persistence across app restart
    app2 = create_app()
    with TestClient(app2) as client2:
        persisted = client2.get("/api/papers").json()
        assert len(persisted) == 2


def test_retry_resumes_from_failed_chunk(temp_env: Path, monkeypatch: pytest.MonkeyPatch):
    """Verify completed synthesis is persisted and not re-requested when retrying after a rate-limit failure."""
    from app.services.ai_provider import AIRateLimitError

    synth_calls = 0
    repro_calls = 0

    async def flaky_call(self, system_prompt: str, user_prompt: str, on_status=None, use_json_mode=True) -> str:
        nonlocal synth_calls, repro_calls
        if "Synthesize the following" in user_prompt:
            synth_calls += 1
        elif "Audit reproducibility documentation" in user_prompt:
            repro_calls += 1
            if repro_calls == 1:
                raise AIRateLimitError("Simulated 429 rate limit on reproducibility audit")
        return _mock_ai_router(system_prompt, user_prompt)

    monkeypatch.setattr(AIProviderClient, "_call_provider", flaky_call)

    pdf = create_academic_pdf(temp_env / "resume_10p.pdf", "Resumable Paper", num_pages=10)
    app = create_app()
    with TestClient(app) as client:
        with pdf.open("rb") as f:
            up = client.post("/api/papers/upload", files=[("files", ("resume_10p.pdf", f, "application/pdf"))])
        assert up.status_code == 200
        paper_id = up.json()["papers"][0]["id"]

        detail = client.get(f"/api/papers/{paper_id}").json()
        assert detail["status"] == "failed"
        assert detail["job"]["chunks_completed"] == 1
        assert synth_calls == 1
        assert repro_calls == 1

        # Retry: synthesis must be skipped (loaded from synthesis_batches), only repro runs
        retry_res = client.post(f"/api/papers/{paper_id}/retry")
        assert retry_res.status_code == 200

        final_detail = client.get(f"/api/papers/{paper_id}").json()
        assert final_detail["status"] == "completed"
        assert final_detail["job"]["chunks_completed"] == 2
        assert synth_calls == 1
        assert repro_calls == 2
