"""Pydantic models for methodology profiles, evidence traceability, and reproducibility audits."""

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field, field_validator

from app.models.coercion import NOT_SPECIFIED, coerce_int_or_none, coerce_str, coerce_str_list


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    PARTIAL = "partial"
    UNVERIFIED = "unverified"


class SourceType(str, Enum):
    AUTHOR_STATED = "author_stated"
    AI_INFERRED = "ai_inferred"


class EvidenceItem(BaseModel):
    id: str = ""
    section_category: str = "methodology"
    claim: str
    page_number: int | None = None
    passage: str = NOT_SPECIFIED
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    source_type: SourceType = SourceType.AUTHOR_STATED

    @field_validator("claim", "passage", "section_category", mode="before")
    @classmethod
    def _norm_str(cls, v: Any) -> str:
        return coerce_str(v)

    @field_validator("page_number", mode="before")
    @classmethod
    def _norm_page(cls, v: Any) -> int | None:
        return coerce_int_or_none(v)


class ResearchOverview(BaseModel):
    research_problem: str = NOT_SPECIFIED
    research_objective: str = NOT_SPECIFIED
    main_contribution: str = NOT_SPECIFIED
    research_domain: str = NOT_SPECIFIED

    @field_validator("*", mode="before")
    @classmethod
    def _norm_fields(cls, v: Any) -> str:
        return coerce_str(v)


class MethodologyProfileData(BaseModel):
    research_design: str = NOT_SPECIFIED
    proposed_methodology: str = NOT_SPECIFIED
    algorithms_or_techniques: list[str] = Field(default_factory=list)
    dataset_name: str = NOT_SPECIFIED
    dataset_source: str = NOT_SPECIFIED
    dataset_size: str = NOT_SPECIFIED
    preprocessing_techniques: list[str] = Field(default_factory=list)
    experimental_setup: str = NOT_SPECIFIED

    @field_validator(
        "research_design",
        "proposed_methodology",
        "dataset_name",
        "dataset_source",
        "dataset_size",
        "experimental_setup",
        mode="before",
    )
    @classmethod
    def _norm_str(cls, v: Any) -> str:
        return coerce_str(v)

    @field_validator("algorithms_or_techniques", "preprocessing_techniques", mode="before")
    @classmethod
    def _norm_list(cls, v: Any) -> list[str]:
        return coerce_str_list(v)


class EvaluationData(BaseModel):
    evaluation_metrics: list[str] = Field(default_factory=list)
    baseline_methods: list[str] = Field(default_factory=list)
    experimental_results: str = NOT_SPECIFIED
    performance_observations: str = NOT_SPECIFIED

    @field_validator("evaluation_metrics", "baseline_methods", mode="before")
    @classmethod
    def _norm_list(cls, v: Any) -> list[str]:
        return coerce_str_list(v)

    @field_validator("experimental_results", "performance_observations", mode="before")
    @classmethod
    def _norm_str(cls, v: Any) -> str:
        return coerce_str(v)


class LimitationsData(BaseModel):
    author_stated_limitations: list[str] = Field(default_factory=list)
    future_directions_by_authors: list[str] = Field(default_factory=list)
    ai_inferred_observations: list[str] = Field(default_factory=list)

    @field_validator("*", mode="before")
    @classmethod
    def _norm_list(cls, v: Any) -> list[str]:
        return coerce_str_list(v)


class ChunkExtractionOutput(BaseModel):
    """Structured extraction from a single document chunk."""

    paper_title_candidate: str = ""
    overview_clues: dict[str, str] = Field(default_factory=dict)
    methodology_clues: dict[str, Any] = Field(default_factory=dict)
    evaluation_clues: dict[str, Any] = Field(default_factory=dict)
    limitations_clues: list[str] = Field(default_factory=list)
    future_work_clues: list[str] = Field(default_factory=list)
    reproducibility_clues: dict[str, Any] = Field(default_factory=dict)
    evidence_items: list[EvidenceItem] = Field(default_factory=list)

    @field_validator("paper_title_candidate", mode="before")
    @classmethod
    def _norm_title(cls, v: Any) -> str:
        return coerce_str(v, default="")

    @field_validator("limitations_clues", "future_work_clues", mode="before")
    @classmethod
    def _norm_lists(cls, v: Any) -> list[str]:
        return coerce_str_list(v)


class SynthesisOutput(BaseModel):
    """Synthesized full paper methodology profile from all chunks."""

    paper_title: str = ""
    overview: ResearchOverview = Field(default_factory=ResearchOverview)
    methodology: MethodologyProfileData = Field(default_factory=MethodologyProfileData)
    evaluation: EvaluationData = Field(default_factory=EvaluationData)
    limitations: LimitationsData = Field(default_factory=LimitationsData)
    evidence: list[EvidenceItem] = Field(default_factory=list)

    @field_validator("paper_title", mode="before")
    @classmethod
    def _norm_title(cls, v: Any) -> str:
        return coerce_str(v, default="")


class MethodologyProfileResponse(BaseModel):
    paper_id: str
    overview: ResearchOverview
    methodology: MethodologyProfileData
    evaluation: EvaluationData
    limitations: LimitationsData
    evidence: list[EvidenceItem]
    ai_provider: str
    ai_model: str
    created_at: str
    updated_at: str


class ReproducibilityStatus(str, Enum):
    AVAILABLE = "available"
    PARTIALLY_SPECIFIED = "partially_specified"
    NOT_SPECIFIED = "not_specified"
    NOT_APPLICABLE = "not_applicable"


class ReproducibilityCriterion(BaseModel):
    criterion: str
    key: str
    status: ReproducibilityStatus = ReproducibilityStatus.NOT_SPECIFIED
    details: str = NOT_SPECIFIED
    evidence_passage: str = ""
    page_number: int | None = None

    @field_validator("criterion", "key", "details", mode="before")
    @classmethod
    def _norm_str(cls, v: Any) -> str:
        return coerce_str(v)

    @field_validator("evidence_passage", mode="before")
    @classmethod
    def _norm_passage(cls, v: Any) -> str:
        return coerce_str(v, default="")

    @field_validator("page_number", mode="before")
    @classmethod
    def _norm_page(cls, v: Any) -> int | None:
        return coerce_int_or_none(v)

    @field_validator("status", mode="before")
    @classmethod
    def _norm_status(cls, v: Any) -> ReproducibilityStatus:
        raw = str(v or "").strip().lower().replace(" ", "_")
        mapping = {
            "available": ReproducibilityStatus.AVAILABLE,
            "specified": ReproducibilityStatus.AVAILABLE,
            "yes": ReproducibilityStatus.AVAILABLE,
            "partially_specified": ReproducibilityStatus.PARTIALLY_SPECIFIED,
            "partial": ReproducibilityStatus.PARTIALLY_SPECIFIED,
            "not_specified": ReproducibilityStatus.NOT_SPECIFIED,
            "missing": ReproducibilityStatus.NOT_SPECIFIED,
            "no": ReproducibilityStatus.NOT_SPECIFIED,
            "not_applicable": ReproducibilityStatus.NOT_APPLICABLE,
            "n/a": ReproducibilityStatus.NOT_APPLICABLE,
        }
        return mapping.get(raw, ReproducibilityStatus.NOT_SPECIFIED)


class ReproducibilityAuditOutput(BaseModel):
    criteria: list[ReproducibilityCriterion] = Field(default_factory=list)
    summary_note: str = (
        "This audit evaluates documentation completeness for reproduction, "
        "not the scientific validity or quality of the research."
    )

    @field_validator("summary_note", mode="before")
    @classmethod
    def _norm_note(cls, v: Any) -> str:
        return coerce_str(
            v,
            default=(
                "This audit evaluates documentation completeness for reproduction, "
                "not the scientific validity or quality of the research."
            ),
        )


class ReproducibilityAuditResponse(ReproducibilityAuditOutput):
    paper_id: str
    created_at: str
    updated_at: str
