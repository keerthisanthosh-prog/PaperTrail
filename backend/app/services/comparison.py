"""Cross-paper methodology comparison and experimental comparability service."""

import json
import uuid
from pathlib import Path

from app.models.comparison import ComparisonOutput, ComparisonResponse
from app.models.paper import PaperStatus
from app.repositories import store
from app.services.ai_provider import AIProviderClient
from app.services.prompts import COMPARISON_SYSTEM, COMPARISON_USER


class AnalysisPreconditionError(Exception):
    """Raised when selected papers are missing or not yet completed."""


async def compare_papers(paper_ids: list[str], db_path: Path | None = None) -> ComparisonResponse:
    """Compare 2+ completed papers using their stored methodology profiles."""
    unique_ids = list(dict.fromkeys(paper_ids))
    if len(unique_ids) < 2:
        raise AnalysisPreconditionError("Select at least two analysed papers to compare.")

    payload_items: list[dict] = []
    title_map: dict[str, str] = {}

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

        title_map[pid] = paper.title
        payload_items.append(
            {
                "paper_id": pid,
                "paper_title": paper.title,
                "overview": profile.overview.model_dump(mode="json"),
                "methodology": profile.methodology.model_dump(mode="json"),
                "evaluation": profile.evaluation.model_dump(mode="json"),
                "limitations": profile.limitations.model_dump(mode="json"),
            }
        )

    ai_client = AIProviderClient()
    user_prompt = COMPARISON_USER.format(
        count=len(payload_items),
        papers_json=json.dumps(payload_items, indent=1)[:26000],
    )
    output = await ai_client.generate_structured(COMPARISON_SYSTEM, user_prompt, ComparisonOutput)

    # Ensure paper IDs and titles match our DB records
    for idx, entry in enumerate(output.papers):
        if idx < len(unique_ids) and entry.paper_id not in title_map:
            entry.paper_id = unique_ids[idx]
        if entry.paper_id in title_map:
            entry.paper_title = title_map[entry.paper_id]

    comparison_id = str(uuid.uuid4())
    return store.save_comparison(
        comparison_id=comparison_id,
        paper_ids=unique_ids,
        output=output,
        ai_provider=ai_client.provider_name,
        ai_model=ai_client.model_name,
        db_path=db_path,
    )
