"""
jobs.py — CareerForge AI
Schema: JobDescription, JobRequirement, MatchResult, and related types.

A JobDescription is an IMMUTABLE record once imported. Its SHA-256 hash
and original text are preserved forever for Application Tracker integrity.

MatchResult is the output of the Hybrid Retrieval (BM25 + Dense + RRF) pipeline.
The classification into DIRECT_MATCH / PARTIAL_MATCH / GAP is DETERMINISTIC —
it is never produced by the LLM alone.

Dependency graph position: imports from evidence.py only.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.schemas.evidence import VerificationStatus


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class RequirementType(str, Enum):
    """
    Whether a job requirement is mandatory or preferred.

    Rules:
        - MANDATORY requirements that have no profile match MUST appear as GAP.
        - PREFERRED requirements that have no match appear as PREFERRED_GAP.
        - The LLM may classify initially; user can override in the UI.
        - Under NO circumstances does a MANDATORY requirement flip to a DIRECT_MATCH
          if the backing evidence node is not VERIFIED or USER_CONFIRMED.
    """

    MANDATORY = "mandatory"
    PREFERRED = "preferred"


class MatchType(str, Enum):
    """
    The classification result for a single job requirement against the profile.

    DIRECT_MATCH  — Exact or synonym keyword match backed by verified evidence.
    PARTIAL_MATCH — Related concept found; some overlap but not a full claim.
    GAP           — No supporting evidence found for a mandatory requirement.
    PREFERRED_GAP — No supporting evidence found for a preferred requirement.

    Critical rule: semantic similarity alone NEVER produces DIRECT_MATCH.
    At least one VERIFIED or USER_CONFIRMED evidence node must be linked.
    """

    DIRECT_MATCH = "direct_match"
    PARTIAL_MATCH = "partial_match"
    GAP = "gap"
    PREFERRED_GAP = "preferred_gap"


class RetrievalMethod(str, Enum):
    """The retrieval signal that surfaced the evidence for a matched requirement."""

    EXACT_KEYWORD = "exact_keyword"         # Literal string match in BM25
    SYNONYM_EXPANSION = "synonym_expansion" # BM25 with synonym dictionary expansion
    SEMANTIC_DENSE = "semantic_dense"       # Dense vector similarity via nomic-embed-text
    HYBRID_RRF = "hybrid_rrf"               # Reciprocal Rank Fusion of BM25 + dense
    USER_MANUAL = "user_manual"             # User manually linked evidence to a requirement


class JobAnalysisStatus(str, Enum):
    PENDING = "pending"
    ANALYZING = "analyzing"
    COMPLETED = "completed"
    FAILED = "failed"


# ---------------------------------------------------------------------------
# Models
# ---------------------------------------------------------------------------


class JobRequirement(BaseModel):
    """
    A single extracted requirement from a job description.
    Can be a skill, a tool, a responsibility, a qualification, or an experience expectation.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^REQ-\d{4}-\d{4}$")
    raw_text: str = Field(
        min_length=3,
        max_length=500,
        description="Verbatim text of the requirement as extracted from the JD.",
    )
    normalized_text: str = Field(
        min_length=3,
        max_length=300,
        description="Cleaned, lowercased version for matching. No punctuation.",
    )
    requirement_type: RequirementType
    category: str = Field(
        description="Semantic category: skill, tool, experience, education, responsibility.",
        pattern=r"^(skill|tool|experience|education|responsibility|other)$",
    )
    keywords: list[str] = Field(
        default_factory=list,
        description="Individual keyword tokens extracted for BM25 indexing.",
    )
    years_required: float | None = Field(
        default=None,
        ge=0.0,
        le=30.0,
        description="Years of experience explicitly required, if stated.",
    )
    is_user_reclassified: bool = Field(
        default=False,
        description="True if the user manually changed mandatory↔preferred classification.",
    )


class JobDescription(BaseModel):
    """
    An immutable record of a job description imported by the user.

    Immutability guarantee:
        - sha256_hash is computed on import and never changes.
        - raw_text is preserved verbatim forever.
        - If the user wants to analyze a different version, a new record is created.
        - Application records reference job_id; changing the job creates a new job_id.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^JOB-\d{4}-\d{4}$")
    company_name: str = Field(min_length=1, max_length=300)
    role_title: str = Field(min_length=2, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    is_remote: bool = False
    raw_text: str = Field(
        min_length=50,
        description="Complete, verbatim original job description text. Never modified.",
    )
    sha256_hash: str = Field(
        pattern=r"^[a-f0-9]{64}$",
        description="SHA-256 of raw_text bytes (UTF-8). Used for change detection.",
    )
    source_file_path: str | None = Field(
        default=None,
        description="Absolute path if imported from a file. None if pasted as text.",
    )
    analysis_status: JobAnalysisStatus = JobAnalysisStatus.PENDING
    mandatory_requirements: list[JobRequirement] = Field(default_factory=list)
    preferred_requirements: list[JobRequirement] = Field(default_factory=list)
    extracted_ats_keywords: list[str] = Field(
        default_factory=list,
        description="Flat keyword list for ATS coverage scoring in the validator.",
    )
    experience_years_required: float | None = Field(
        default=None,
        ge=0.0,
        le=30.0,
        description="Overall years of experience required, if explicitly stated.",
    )
    education_requirements: list[str] = Field(
        default_factory=list,
        description="Degree requirements stated in the JD.",
    )
    imported_at: datetime
    analysis_completed_at: datetime | None = None
    injection_scan_passed: bool = Field(
        default=False,
        description="True only if InjectionScrubber passed this document cleanly.",
    )

    @model_validator(mode="after")
    def injection_scan_required(self) -> "JobDescription":
        # A JobDescription with a completed analysis must have passed injection scan.
        if (
            self.analysis_status == JobAnalysisStatus.COMPLETED
            and not self.injection_scan_passed
        ):
            raise ValueError(
                "JobDescription analysis cannot be COMPLETED without injection_scan_passed=True."
            )
        return self


class MatchedRequirement(BaseModel):
    """
    The match result for ONE job requirement against the career profile.

    For DIRECT_MATCH: evidence_ids must be non-empty.
    For PARTIAL_MATCH: evidence_ids contains the closest partial evidence.
    For GAP / PREFERRED_GAP: evidence_ids is empty.
    """

    model_config = ConfigDict(strict=True)

    requirement_id: str = Field(description="FK → JobRequirement.id")
    requirement_text: str = Field(max_length=500)
    requirement_type: RequirementType
    match_type: MatchType
    retrieval_method: RetrievalMethod | None = Field(
        default=None,
        description="The retrieval signal that surfaced this match. None for GAP.",
    )
    matched_profile_entity: str | None = Field(
        default=None,
        max_length=200,
        description="The profile entity that matched (skill name, project title, etc.).",
    )
    evidence_ids: list[str] = Field(
        default_factory=list,
        description="EvidenceNode IDs supporting the match. MUST be non-empty for DIRECT_MATCH.",
    )
    evidence_verification_status: VerificationStatus | None = Field(
        default=None,
        description="The weakest verification status among all linked evidence nodes.",
    )
    similarity_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="RRF fusion score. For informational purposes only; not used for classification.",
    )
    gap_explanation: str | None = Field(
        default=None,
        max_length=300,
        description="LLM-generated 1-sentence gap explanation. Only for GAP and PARTIAL_MATCH.",
    )
    tailoring_note: str | None = Field(
        default=None,
        max_length=300,
        description="Actionable suggestion for how to position this in the resume.",
    )

    @model_validator(mode="after")
    def evidence_required_for_direct_match(self) -> "MatchedRequirement":
        if self.match_type == MatchType.DIRECT_MATCH and not self.evidence_ids:
            raise ValueError(
                f"DIRECT_MATCH for requirement '{self.requirement_text}' "
                "must have at least one evidence_id. "
                "Semantic similarity alone cannot produce a DIRECT_MATCH."
            )
        return self

    @model_validator(mode="after")
    def gap_evidence_must_be_empty(self) -> "MatchedRequirement":
        gap_types = {MatchType.GAP, MatchType.PREFERRED_GAP}
        if self.match_type in gap_types and self.evidence_ids:
            raise ValueError(
                f"Match type {self.match_type} must have empty evidence_ids. "
                "If evidence exists, reclassify as PARTIAL_MATCH."
            )
        return self


class MatchResult(BaseModel):
    """
    The complete match report for one (profile_revision, job_id) pair.
    Generated by the Hybrid Retrieval engine. Reviewed by the user before generation.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^MTC-\d{4}-\d{4}$")
    job_id: str = Field(description="FK → JobDescription.id")
    profile_id: str = Field(description="FK → CareerProfile.id")
    profile_revision: int = Field(ge=1)
    direct_matches: list[MatchedRequirement] = Field(default_factory=list)
    partial_matches: list[MatchedRequirement] = Field(default_factory=list)
    mandatory_gaps: list[MatchedRequirement] = Field(default_factory=list)
    preferred_gaps: list[MatchedRequirement] = Field(default_factory=list)
    mandatory_coverage_pct: float = Field(
        ge=0.0,
        le=100.0,
        description="Percentage of mandatory requirements that are DIRECT_MATCH.",
    )
    keyword_coverage_pct: float = Field(
        ge=0.0,
        le=100.0,
        description="Percentage of extracted ATS keywords present in the profile.",
    )
    user_review_status: str = Field(
        default="pending",
        pattern=r"^(pending|reviewed|approved)$",
    )
    generated_at: datetime
    reviewed_at: datetime | None = None

    @model_validator(mode="after")
    def all_matched_requirements_have_valid_types(self) -> "MatchResult":
        for req in self.direct_matches:
            if req.match_type != MatchType.DIRECT_MATCH:
                raise ValueError(
                    f"Requirement in direct_matches list has match_type={req.match_type}. "
                    "All items in direct_matches must have match_type=DIRECT_MATCH."
                )
        for req in self.mandatory_gaps:
            if req.match_type != MatchType.GAP:
                raise ValueError(
                    f"Requirement in mandatory_gaps list has match_type={req.match_type}. "
                    "All items in mandatory_gaps must have match_type=GAP."
                )
        return self
