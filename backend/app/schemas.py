"""Shared Pydantic v2 API contracts for BriefReady.

Strictly mirrors Section 3 and Section 4 of PROJECT_SPEC.md.
"""

from __future__ import annotations

from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

Pillar = Literal[
    "Deliverables",
    "Timeline",
    "Budget",
    "Content Ownership",
    "Definition of Done",
    "Revision Policy",
]
Status = Literal["Confirmed", "Unclear", "Missing"]
ProjectTypeInput = Literal[
    "Auto",
    "Web / App",
    "UI/UX Design",
    "Content / Marketing",
    "General",
]
DetectedArchetype = Literal[
    "Web / App",
    "UI/UX Design",
    "Content / Marketing",
    "General",
]
VerificationMethod = Literal[
    "exact",
    "fuzzy",
    "deterministic_missing",
    "rejected_hallucination",
]
QuestionTier = Literal["Critical Blocker", "Kickoff Clarification"]


class HealthResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    service: str = "briefready-api"
    version: str = "2.0.0"


class AnalyzeRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    raw_text: str = Field(
        ...,
        description="Client project request text (trimmed length 10..8000).",
    )
    pii_masked: bool = False
    project_type: ProjectTypeInput = "Auto"

    @field_validator("raw_text")
    @classmethod
    def validate_trimmed_length(cls, value: str) -> str:
        """Validate trimmed length without altering raw_text span indices."""
        trimmed_length = len(value.strip())
        if trimmed_length < 10:
            raise ValueError(
                "raw_text must contain at least 10 non-whitespace characters."
            )
        if trimmed_length > 8000:
            raise ValueError(
                "raw_text must not exceed 8000 characters after trimming."
            )
        return value


class VagueTerm(BaseModel):
    model_config = ConfigDict(extra="ignore")

    term: str
    category: str
    start: int = Field(..., ge=0)
    end: int = Field(..., ge=0)
    risk_reason: str


class AuditItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    pillar: Pillar
    label: str
    status: Status
    value: str
    exact_quote: Optional[str] = None
    span_start: Optional[int] = None
    span_end: Optional[int] = None
    verification_method: VerificationMethod
    explanation: str


class BriefSection(BaseModel):
    model_config = ConfigDict(extra="ignore")

    pillar: Pillar
    status: Status
    content: str
    source_item_ids: list[str] = Field(default_factory=list)


class DeliverableItem(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    text: str
    status: Status
    checked: bool = False
    source_item_id: Optional[str] = None


class DraftBrief(BaseModel):
    model_config = ConfigDict(extra="ignore")

    project_summary: str
    sections: list[BriefSection] = Field(default_factory=list)
    deliverables_checklist: list[DeliverableItem] = Field(default_factory=list)


class ClientQuestion(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: str
    tier: QuestionTier
    pillar: Pillar
    question: str
    why_it_matters: str


class VerificationStats(BaseModel):
    model_config = ConfigDict(extra="ignore")

    confirmed_count: int = 0
    unclear_count: int = 0
    missing_count: int = 0
    hallucinations_blocked: int = 0
    fuzzy_matches_recovered: int = 0
    latency_ms: int = 0
    model_used: str = ""


class AnalyzeResponse(BaseModel):
    model_config = ConfigDict(extra="ignore")

    request_id: str
    original_text: str
    detected_archetype: DetectedArchetype
    vague_terms: list[VagueTerm] = Field(default_factory=list)
    audit_items: list[AuditItem] = Field(default_factory=list)
    draft_brief: DraftBrief
    client_questions: list[ClientQuestion] = Field(default_factory=list)
    verification_stats: VerificationStats
