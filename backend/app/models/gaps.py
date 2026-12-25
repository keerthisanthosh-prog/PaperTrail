"""Pydantic models for cross-paper research gap discovery."""

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator

from app.models.coercion import NOT_SPECIFIED, coerce_int_or_none, coerce_str, coerce_str_list


class GapClassification(str, Enum):
    EVIDENCE_SUPPORTED = "evidence_supported"
    AI_SUGGESTED = "ai_suggested"


class GapRequest(BaseModel):
    paper_ids: list[str] = Field(..., min_length=2)


class GapEvidenceRef(BaseModel):
    paper_id: str = ""
    paper_title: str = ""
    page_number: int | None = None
    passage: str = NOT_SPECIFIED

    @field_validator("paper_id", "paper_title", "passage", mode="before")
    @classmethod
    def _norm_str(cls, v: Any) -> str:
        return coerce_str(v, default="")

    @field_validator("page_number", mode="before")
    @classmethod
    def _norm_page(cls, v: Any) -> int | None:
        return coerce_int_or_none(v)


class ResearchGapItem(BaseModel):
    title: str
    category: str = "research_opportunity"
    classification: GapClassification = GapClassification.EVIDENCE_SUPPORTED
    description: str
    why_opportunity: str = NOT_SPECIFIED
    supporting_papers: list[str] = Field(default_factory=list)
    evidence_refs: list[GapEvidenceRef] = Field(default_factory=list)

    @field_validator("title", "category", "description", "why_opportunity", mode="before")
    @classmethod
    def _norm_str(cls, v: Any) -> str:
        return coerce_str(v)

    @field_validator("supporting_papers", mode="before")
    @classmethod
    def _norm_papers(cls, v: Any) -> list[str]:
        return coerce_str_list(v)

    @field_validator("classification", mode="before")
    @classmethod
    def _norm_cls(cls, v: Any) -> GapClassification:
        raw = str(v or "").strip().lower()
        if "ai" in raw or "suggest" in raw or "infer" in raw:
            return GapClassification.AI_SUGGESTED
        return GapClassification.EVIDENCE_SUPPORTED


class ResearchGapOutput(BaseModel):
    repeated_limitations: list[str] = Field(default_factory=list)
    commonly_used_datasets: list[str] = Field(default_factory=list)
    frequently_used_algorithms: list[str] = Field(default_factory=list)
    underexplored_approaches: list[str] = Field(default_factory=list)
    missing_or_limited_evaluations: list[str] = Field(default_factory=list)
    methodological_differences: list[str] = Field(default_factory=list)
    gaps: list[ResearchGapItem] = Field(default_factory=list)
    scope_disclaimer: str = (
        "Observations are scoped strictly to the analysed papers in this set "
        "and do not claim global novelty across all published literature."
    )

    @field_validator(
        "repeated_limitations",
        "commonly_used_datasets",
        "frequently_used_algorithms",
        "underexplored_approaches",
        "missing_or_limited_evaluations",
        "methodological_differences",
        mode="before",
    )
    @classmethod
    def _norm_lists(cls, v: Any) -> list[str]:
        return coerce_str_list(v)

    @field_validator("scope_disclaimer", mode="before")
    @classmethod
    def _norm_disclaimer(cls, v: Any) -> str:
        return coerce_str(v)


class ResearchGapResponse(ResearchGapOutput):
    id: str
    paper_ids: list[str]
    ai_provider: str
    ai_model: str
    created_at: str
