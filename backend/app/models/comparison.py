"""Pydantic models for cross-paper comparison and experimental comparability."""

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator

from app.models.coercion import NOT_SPECIFIED, coerce_str, coerce_str_list


class ComparabilityLevel(str, Enum):
    DIRECTLY_COMPARABLE = "directly_comparable"
    PARTIALLY_COMPARABLE = "partially_comparable"
    NOT_DIRECTLY_COMPARABLE = "not_directly_comparable"


class ComparisonRequest(BaseModel):
    paper_ids: list[str] = Field(..., min_length=2)


class PaperComparisonEntry(BaseModel):
    paper_id: str
    paper_title: str
    research_objective: str = NOT_SPECIFIED
    research_methodology: str = NOT_SPECIFIED
    algorithms: list[str] = Field(default_factory=list)
    datasets: str = NOT_SPECIFIED
    dataset_sizes: str = NOT_SPECIFIED
    preprocessing_techniques: list[str] = Field(default_factory=list)
    experimental_conditions: str = NOT_SPECIFIED
    evaluation_metrics: list[str] = Field(default_factory=list)
    baseline_methods: list[str] = Field(default_factory=list)
    results: str = NOT_SPECIFIED
    author_stated_limitations: list[str] = Field(default_factory=list)

    @field_validator(
        "paper_id",
        "paper_title",
        "research_objective",
        "research_methodology",
        "datasets",
        "dataset_sizes",
        "experimental_conditions",
        "results",
        mode="before",
    )
    @classmethod
    def _norm_str(cls, v: Any) -> str:
        return coerce_str(v)

    @field_validator(
        "algorithms",
        "preprocessing_techniques",
        "evaluation_metrics",
        "baseline_methods",
        "author_stated_limitations",
        mode="before",
    )
    @classmethod
    def _norm_list(cls, v: Any) -> list[str]:
        return coerce_str_list(v)


class ComparabilityAssessment(BaseModel):
    overall_label: ComparabilityLevel = ComparabilityLevel.PARTIALLY_COMPARABLE
    explanation: str = NOT_SPECIFIED
    incompatibility_reasons: list[str] = Field(default_factory=list)
    shared_conditions: list[str] = Field(default_factory=list)
    methodological_differences: list[str] = Field(default_factory=list)
    ranking_warning: str = (
        "Performance numbers from differing experimental configurations cannot be "
        "used to rank these papers directly."
    )

    @field_validator("overall_label", mode="before")
    @classmethod
    def _norm_label(cls, v: Any) -> ComparabilityLevel:
        raw = str(v or "").strip().lower().replace(" ", "_")
        if "not" in raw:
            return ComparabilityLevel.NOT_DIRECTLY_COMPARABLE
        if "direct" in raw and "partial" not in raw:
            return ComparabilityLevel.DIRECTLY_COMPARABLE
        return ComparabilityLevel.PARTIALLY_COMPARABLE

    @field_validator("explanation", "ranking_warning", mode="before")
    @classmethod
    def _norm_str(cls, v: Any) -> str:
        return coerce_str(v)

    @field_validator(
        "incompatibility_reasons",
        "shared_conditions",
        "methodological_differences",
        mode="before",
    )
    @classmethod
    def _norm_list(cls, v: Any) -> list[str]:
        return coerce_str_list(v)


class ComparisonOutput(BaseModel):
    papers: list[PaperComparisonEntry] = Field(default_factory=list)
    comparability: ComparabilityAssessment = Field(default_factory=ComparabilityAssessment)
    key_similarities: list[str] = Field(default_factory=list)
    key_differences: list[str] = Field(default_factory=list)

    @field_validator("key_similarities", "key_differences", mode="before")
    @classmethod
    def _norm_list(cls, v: Any) -> list[str]:
        return coerce_str_list(v)


class ComparisonResponse(ComparisonOutput):
    id: str
    paper_ids: list[str]
    ai_provider: str
    ai_model: str
    created_at: str
