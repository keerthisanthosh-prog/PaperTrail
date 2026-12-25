"""Cross-paper research gap discovery and evidence classification service."""

import json
import uuid
from pathlib import Path

from app.models.gaps import ResearchGapOutput, ResearchGapResponse
from app.models.paper import PaperStatus
from app.repositories import store
from app.services.ai_provider import AIProviderClient
from app.services.comparison import AnalysisPreconditionError
from app.services.prompts import GAPS_SYSTEM, GAPS_USER


async def analyse_research_gaps(paper_ids: list[str], db_path: Path | None = None) -> ResearchGapResponse:
    """Analyse 2+ completed papers collectively to discover patterns and evidence-backed gaps."""
    unique_ids = list(dict.fromkeys(paper_ids))
    if len(unique_ids) < 2:
        raise AnalysisPreconditionError("Select at least two analysed papers for cross-paper gap analysis.")

    payload_items: list[dict] = []
    for pid in unique_ids:
        paper = store.get_paper(pid, db_path=db_path)
        if not paper:
            raise AnalysisPreconditionError(f"Paper '{pid}' was not found.")
        if paper.status != PaperStatus.COMPLETED:
            raise AnalysisPreconditionError(
                f"Paper '{paper.title}' is not yet completed (current status: {paper.status.value})."
            )
        profile = store.get_methodology_profile(pid, db_path=db_path)
        if not profile:
            raise AnalysisPreconditionError(f"Methodology profile missing for '{paper.title}'.")

        payload_items.append(
            {
                "paper_id": pid,
                "paper_title": paper.title,
                "overview": profile.overview.model_dump(mode="json"),
                "methodology": profile.methodology.model_dump(mode="json"),
                "evaluation": profile.evaluation.model_dump(mode="json"),
                "limitations": profile.limitations.model_dump(mode="json"),
                "verified_evidence": [
                    {
                        "claim": ev.claim,
                        "page_number": ev.page_number,
                        "passage": ev.passage,
                        "verification_status": ev.verification_status.value,
                    }
                    for ev in profile.evidence[:12]
                ],
            }
        )

    ai_client = AIProviderClient()
    user_prompt = GAPS_USER.format(
        count=len(payload_items),
        papers_json=json.dumps(payload_items, indent=1)[:26000],
    )
    output = await ai_client.generate_structured(GAPS_SYSTEM, user_prompt, ResearchGapOutput)

    gap_id = str(uuid.uuid4())
    return store.save_gap_analysis(
        gap_id=gap_id,
        paper_ids=unique_ids,
        output=output,
        ai_provider=ai_client.provider_name,
        ai_model=ai_client.model_name,
        db_path=db_path,
    )
