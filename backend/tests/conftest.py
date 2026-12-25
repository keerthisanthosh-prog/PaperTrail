"""Shared pytest fixtures and realistic academic PDF generators."""

from pathlib import Path
import sys
from fpdf import FPDF
import pytest

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def create_academic_pdf(output_path: Path, title: str, num_pages: int = 5) -> Path:
    """Generate a realistic multi-page academic PDF with structured sections."""
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_margins(15, 15, 15)

    sections = [
        ("Abstract", "This study investigates automated software defect prediction using graph neural networks and abstract syntax tree representations across open-source Java repositories."),
        ("1. Introduction", "Software quality assurance requires early identification of defect-prone modules. Existing static metrics often miss structural dependencies across files."),
        ("2. Methodology", "We propose AST-GNN, a two-stage graph attention network trained on Control Flow Graphs and Abstract Syntax Trees. Preprocessing includes comment stripping, token normalization, and class-imbalance SMOTE oversampling. The dataset consists of 12,400 Java classes from the PROMISE repository (source: Zenodo benchmark archive)."),
        ("3. Experimental Setup", "Experiments were conducted on an NVIDIA RTX 3090 GPU with 24GB VRAM using PyTorch 2.1. Hyperparameters: learning rate 0.001, AdamW optimizer, batch size 64, dropout 0.3, 50 epochs, 5-fold stratified cross-validation."),
        ("4. Evaluation", "We evaluate using F1-score, AUC-ROC, and Matthews Correlation Coefficient (MCC) against Random Forest, XGBoost, and CodeBERT baselines. AST-GNN achieves 0.84 F1 and 0.89 AUC-ROC."),
        ("5. Limitations", "Author-stated limitations: our evaluation is restricted to Java repositories and does not include cross-language C++ or Python projects. Furthermore, source code for the preprocessing pipeline is not yet publicly released due to institutional review."),
        ("6. Conclusion and Future Work", "Future work will extend AST-GNN to multi-language repositories and evaluate temporal train/test splits."),
    ]

    filler = (
        "Experimental observations confirm that structural program representations improve recall "
        "on complex inheritance hierarchies while maintaining comparable precision across balanced folds. "
        "Additional ablation runs measured sensitivity to neighborhood aggregation depth and token vocabulary size. "
    )

    for page_idx in range(1, num_pages + 1):
        pdf.add_page()
        if page_idx == 1:
            pdf.set_font("Helvetica", "B", 15)
            pdf.multi_cell(0, 8, title)
            pdf.ln(3)

        sec_idx = min(page_idx - 1, len(sections) - 1)
        heading, body = sections[sec_idx]
        pdf.set_font("Helvetica", "B", 12)
        pdf.multi_cell(0, 7, f"{heading} (Section Page {page_idx})")
        pdf.ln(1)
        pdf.set_font("Helvetica", "", 10)
        pdf.multi_cell(0, 5.5, body)
        pdf.ln(2)
        for _ in range(4):
            pdf.multi_cell(0, 5.5, filler)
            pdf.ln(1)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(output_path))
    return output_path


def create_scanned_pdf(output_path: Path) -> Path:
    """Create a valid PDF with zero extractable text (simulating a scanned/image-only PDF)."""
    pdf = FPDF()
    pdf.add_page()
    pdf.set_draw_color(180, 180, 180)
    pdf.rect(20, 20, 170, 240)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf.output(str(output_path))
    return output_path


@pytest.fixture
def temp_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolate SQLite DB, upload dir, and reports dir per test."""
    db_file = tmp_path / "test_papertrail.db"
    upload_dir = tmp_path / "uploads"
    reports_dir = tmp_path / "reports"
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("UPLOAD_DIR", str(upload_dir))
    monkeypatch.setenv("REPORTS_DIR", str(reports_dir))
    monkeypatch.setenv("AI_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "test-key-not-real")

    from app.config import get_settings
    from app.database import init_database

    get_settings.cache_clear()
    init_database(db_file)
    yield tmp_path
    get_settings.cache_clear()
