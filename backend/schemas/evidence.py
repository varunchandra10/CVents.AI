"""
evidence.py — CareerForge AI
Schema: EvidenceNode and supporting types.

EvidenceNode is the atomic unit of the Career Knowledge Graph.
Every single fact, claim, metric, skill, or achievement in the system
MUST trace back to at least one EvidenceNode that links it to a
specific raw excerpt in a specific source document.

This file has ZERO imports from other schema files.
It is the foundational leaf-node dependency for profile.py, jobs.py,
generation.py, and guardrails.py.

Dependency graph position: ROOT (no internal schema imports)
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class VerificationStatus(str, Enum):
    """
    Lifecycle status of a single evidence node or profile claim.

    Transitions (only forward, never back without explicit user action):
        NEEDS_REVIEW  ──► USER_CONFIRMED
        NEEDS_REVIEW  ──► REJECTED
        VERIFIED      ──► USER_CONFIRMED   (auto-high-confidence → user ratifies)
        VERIFIED      ──► REJECTED         (user overrides)

    Rules:
        - Only USER_CONFIRMED and VERIFIED facts may be used in generation.
        - NEEDS_REVIEW facts are shown in the HITL Review Queue only.
        - REJECTED facts are archived but excluded from all downstream use.
        - The LLM never sets a status to USER_CONFIRMED — only user action does.
    """

    VERIFIED = "VERIFIED"               # High-confidence auto-extraction (>= 0.85)
    USER_CONFIRMED = "USER_CONFIRMED"   # Explicitly confirmed by the user in the UI
    NEEDS_REVIEW = "NEEDS_REVIEW"       # Extraction confidence < 0.85 or conflict detected
    REJECTED = "REJECTED"               # User explicitly rejected — excluded from generation


class ClaimType(str, Enum):
    """
    The semantic category of the claim an EvidenceNode supports.
    Used by the Claim Decomposer and the matching engine for typed retrieval.
    """

    TOOL = "tool"                       # A specific technology, library, language, framework
    RESPONSIBILITY = "responsibility"   # A job duty or project task
    METRIC = "metric"                   # A quantitative result (numbers, percentages, throughput)
    ROLE = "role"                       # A job title, internship title, or project role
    DEGREE = "degree"                   # An academic qualification
    CERTIFICATION = "certification"     # A professional certification or course credential
    PUBLICATION = "publication"         # A research paper, article, or poster
    SKILL_CONCEPT = "skill_concept"     # A higher-level skill domain (e.g. "Machine Learning")
    DATE = "date"                       # A temporal claim (graduation date, project period)
    ACHIEVEMENT = "achievement"         # An award, ranking, or recognition
    CONTRIBUTION = "contribution"       # Individual vs. team contribution statement
    OTHER = "other"                     # Does not fit cleanly into any above category


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class EvidenceNode(BaseModel):
    """
    One atomic, traceable claim extracted from a source document.

    Design rules:
        - id format: "EVI-YYYY-NNNN" (e.g., "EVI-2026-0042")
        - raw_excerpt is ALWAYS the verbatim text from the source — never paraphrased.
        - page_number is 1-indexed. None for formats without page concept (Markdown, TXT).
        - confidence_score is the LLM extraction model's self-assessed probability [0.0, 1.0].
          It is NOT the NLI entailment score (that lives in EntailmentResult in guardrails.py).
        - verification_status may only be set to USER_CONFIRMED by user action, never by LLM.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(
        pattern=r"^EVI-\d{4}-\d{4}$",
        description="Unique evidence ID in format EVI-YYYY-NNNN",
    )
    source_doc_id: str = Field(
        description="FK → SourceDocument.id. The file this excerpt came from.",
    )
    page_number: int | None = Field(
        default=None,
        ge=1,
        description="1-indexed page number. None for Markdown/TXT formats.",
    )
    raw_excerpt: str = Field(
        min_length=5,
        max_length=4000,
        description="Verbatim text from the source document. Never paraphrased.",
    )
    claim_type: ClaimType
    confidence_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Extraction model confidence. >= 0.85 → VERIFIED, < 0.85 → NEEDS_REVIEW.",
    )
    verification_status: VerificationStatus
    created_at: datetime
    reviewed_at: datetime | None = None


class EvidenceNodeCreate(BaseModel):
    """Input schema for creating a new EvidenceNode (id and created_at are server-assigned)."""

    model_config = ConfigDict(strict=True)

    source_doc_id: str
    page_number: int | None = Field(default=None, ge=1)
    raw_excerpt: str = Field(min_length=5, max_length=4000)
    claim_type: ClaimType
    confidence_score: float = Field(ge=0.0, le=1.0)


class EvidenceStatusUpdate(BaseModel):
    """
    Payload for a user action that changes an EvidenceNode's verification status.
    Only USER_CONFIRMED and REJECTED are valid targets for user action.
    """

    model_config = ConfigDict(strict=True)

    new_status: VerificationStatus = Field(
        description="Must be USER_CONFIRMED or REJECTED. VERIFIED is set by the system only.",
    )
    corrected_text: str | None = Field(
        default=None,
        max_length=4000,
        description="If the user corrects the extracted text before confirming, store it here.",
    )

    def model_post_init(self, __context: object) -> None:
        if self.new_status == VerificationStatus.VERIFIED:
            raise ValueError(
                "VERIFIED status is set by the extraction system only. "
                "Use USER_CONFIRMED to ratify a fact."
            )
