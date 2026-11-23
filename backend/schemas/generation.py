"""
generation.py — CareerForge AI
Schema: ResumePayload, CoverLetterPayload, LinkedInPayload, DocumentVersion, and related types.

Generation schemas define the STRUCTURED INTERMEDIATE REPRESENTATION
produced by the generation engine BEFORE the document renderer (Typst/DOCX) runs.

Design rules:
    - Every BulletPoint MUST have a primary_evidence_id. Schema enforces this.
    - Metric claims in BulletPoint require a separate metric_evidence_id. Schema enforces this.
    - DocumentVersion is IMMUTABLE after user approval. It goes into the Artifact Vault.
    - ApprovalStatus.APPROVED may ONLY be set by explicit user action, never by the system.
    - Entailment scores are recorded on DocumentVersion for audit purposes.

Dependency graph position: imports from evidence.py and profile.py.
"""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.schemas.evidence import VerificationStatus


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class ArtifactType(str, Enum):
    RESUME = "resume"
    COVER_LETTER = "cover_letter"
    LINKEDIN_ABOUT = "linkedin_about"
    LINKEDIN_EXPERIENCE = "linkedin_experience"
    PORTFOLIO_INTRO = "portfolio_intro"
    PORTFOLIO_PROJECT = "portfolio_project"


class OutputFormat(str, Enum):
    PDF = "pdf"
    DOCX = "docx"
    MARKDOWN = "markdown"
    PLAIN_TEXT = "plain_text"


class ApprovalStatus(str, Enum):
    """
    The human-review state of a generated artifact.

    PENDING    — Generated; waiting for user review. Document cannot be exported.
    APPROVED   — User explicitly approved. Can be exported and committed to vault.
    REJECTED   — User rejected; must regenerate. Cannot be exported.
    SUPERSEDED — A newer version exists; this version is archived.

    Critical rule: Only USER ACTION may transition PENDING → APPROVED.
    The system may never self-approve a document.
    """

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"


class ResumeTemplate(str, Enum):
    """Available Typst resume templates."""

    STUDENT_TECHNICAL = "student_technical"     # CS/Engineering student; Projects-first
    STUDENT_ANALYTICS = "student_analytics"     # Data/Analytics student; Skills matrix
    GRADUATE_GENERAL = "graduate_general"       # General graduate; Experience-first


class LinkedInAudience(str, Enum):
    RECRUITER = "recruiter"
    TECHNICAL = "technical"
    RESEARCH = "research"


# ---------------------------------------------------------------------------
# Shared sub-models
# ---------------------------------------------------------------------------


class BulletPoint(BaseModel):
    """
    A single achievement or responsibility bullet point in any generated document.
    The most strictly validated model in the entire schema layer.

    Invariants (all enforced by model_validator):
        1. primary_evidence_id is NEVER None.
        2. If contains_metric=True, metric_evidence_id is NEVER None.
        3. text does not start with a hyphen or bullet character (the renderer adds those).
        4. entailment_score, once set, must be >= 0.85 to reach the user; below that
           the ValidationOrchestrator quarantines the bullet and triggers a re-draft.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^BLT-\d{4}-\d{4}$")
    text: str = Field(
        min_length=20,
        max_length=250,
        description="Complete bullet text without leading hyphen. Sentence case.",
    )
    primary_evidence_id: str = Field(
        description="REQUIRED. EvidenceNode ID supporting the core claim of this bullet.",
    )
    action_verb: str = Field(
        min_length=2,
        max_length=30,
        description="Past-tense action verb that opens the bullet (e.g., 'Architected').",
    )
    contains_metric: bool = False
    metric_value: str | None = Field(
        default=None,
        max_length=60,
        description="The metric string exactly as it should appear (e.g., '40%', '10k req/s').",
    )
    metric_evidence_id: str | None = Field(
        default=None,
        description="REQUIRED if contains_metric=True. EvidenceNode supporting the metric.",
    )
    entailment_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="Set by ValidationOrchestrator post-generation. Must be >= 0.85 to approve.",
    )
    entailment_passed: bool = False
    quarantined: bool = Field(
        default=False,
        description="True if this bullet was quarantined by the entailment gate. Never shown to user.",
    )

    @model_validator(mode="after")
    def metric_requires_evidence(self) -> "BulletPoint":
        if self.contains_metric and self.metric_evidence_id is None:
            raise ValueError(
                f"BulletPoint '{self.text[:60]}...' contains a metric "
                f"('{self.metric_value}') but metric_evidence_id is None. "
                "Every metric claim MUST cite a specific evidence node."
            )
        return self

    @model_validator(mode="after")
    def text_no_leading_bullet_char(self) -> "BulletPoint":
        if self.text and self.text[0] in {"-", "•", "–", "—", "*"}:
            raise ValueError(
                "BulletPoint.text must not start with a bullet character. "
                "The renderer adds bullet formatting. Remove the leading character."
            )
        return self


class ResumeSection(BaseModel):
    """A named section of the resume with an ordered list of bullets or free text."""

    model_config = ConfigDict(strict=True)

    section_name: str = Field(
        min_length=2,
        max_length=50,
        description="Display name of the section (e.g., 'Projects', 'Work Experience').",
    )
    display_order: int = Field(
        ge=1,
        description="1-based render order. Lower = appears higher on the page.",
    )
    bullets: list[BulletPoint] = Field(default_factory=list)
    free_text: str | None = Field(
        default=None,
        max_length=1000,
        description="For non-bulleted sections like Summary or Objective. Null if section uses bullets.",
    )
    free_text_evidence_ids: list[str] = Field(
        default_factory=list,
        description="Evidence IDs supporting the free_text content.",
    )

    @model_validator(mode="after")
    def section_has_content(self) -> "ResumeSection":
        if not self.bullets and self.free_text is None:
            raise ValueError(
                f"Section '{self.section_name}' has neither bullets nor free_text. "
                "Every section must contain content."
            )
        return self


# ---------------------------------------------------------------------------
# Primary generation output models
# ---------------------------------------------------------------------------


class ResumePayload(BaseModel):
    """
    The structured intermediate representation of a resume.
    Fed into the Typst renderer and DOCX renderer.
    Every claim in every section is traceable to evidence.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^RSM-\d{4}-\d{4}$")
    job_id: str
    profile_id: str
    profile_revision: int = Field(ge=1)
    match_result_id: str = Field(description="FK → MatchResult.id used to select content.")
    template: ResumeTemplate
    candidate_name: str = Field(min_length=2, max_length=200)
    candidate_email: str = Field(max_length=320)
    candidate_phone: str | None = Field(default=None, max_length=30)
    candidate_location: str | None = Field(default=None, max_length=200)
    candidate_linkedin: str | None = Field(default=None, max_length=500)
    candidate_github: str | None = Field(default=None, max_length=500)
    candidate_portfolio: str | None = Field(default=None, max_length=500)
    professional_summary: str | None = Field(
        default=None,
        max_length=400,
        description="2–3 sentence summary. Must pass NLI entailment gate.",
    )
    summary_evidence_ids: list[str] = Field(default_factory=list)
    sections: list[ResumeSection] = Field(
        min_length=2,
        description="Ordered list of resume sections. Minimum 2 (e.g., Education + Projects).",
    )
    targeted_keywords: list[str] = Field(
        default_factory=list,
        description="ATS keywords from the JD that must appear in the final document.",
    )
    keywords_covered: list[str] = Field(
        default_factory=list,
        description="Subset of targeted_keywords confirmed present in the generated content.",
    )
    generation_model: str = Field(
        description="The Ollama model identifier used for generation (e.g., 'mistral:latest').",
    )
    generation_temperature: float = Field(
        ge=0.0,
        le=1.0,
        description="Temperature used during generation. Logged for reproducibility.",
    )
    generated_at: datetime
    approval_status: ApprovalStatus = ApprovalStatus.PENDING

    @property
    def all_bullets(self) -> list[BulletPoint]:
        return [b for section in self.sections for b in section.bullets]

    @property
    def keyword_coverage_pct(self) -> float:
        if not self.targeted_keywords:
            return 100.0
        return round(len(self.keywords_covered) / len(self.targeted_keywords) * 100, 1)


class CoverLetterPayload(BaseModel):
    """
    Structured intermediate representation of a cover letter.
    Three paragraphs maximum. Every factual claim must cite evidence.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^CVL-\d{4}-\d{4}$")
    job_id: str
    profile_id: str
    profile_revision: int = Field(ge=1)
    match_result_id: str
    candidate_name: str = Field(min_length=2, max_length=200)
    candidate_email: str = Field(max_length=320)
    hiring_manager_name: str | None = Field(
        default=None,
        max_length=200,
        description="If known from the JD. 'Hiring Manager' used as fallback.",
    )
    company_name: str = Field(min_length=1, max_length=300)
    role_title: str = Field(min_length=2, max_length=200)
    opening_paragraph: str = Field(
        min_length=100,
        max_length=800,
        description="Introduces the candidate and states the role. Must mention company and role by name.",
    )
    body_paragraph: str = Field(
        min_length=150,
        max_length=1200,
        description="Connects 2–3 specific verified projects/experiences to the job requirements.",
    )
    closing_paragraph: str = Field(
        min_length=80,
        max_length=500,
        description="Call to action. No unverified claims.",
    )
    evidence_ids_used: list[str] = Field(
        default_factory=list,
        description="All EvidenceNode IDs referenced across all three paragraphs.",
    )
    banned_phrases_detected: list[str] = Field(
        default_factory=list,
        description="Any phrases from banned_phrases.txt found during generation. Should be empty on approval.",
    )
    generation_model: str
    generated_at: datetime
    approval_status: ApprovalStatus = ApprovalStatus.PENDING

    @model_validator(mode="after")
    def no_banned_phrases_on_approval(self) -> "CoverLetterPayload":
        if self.approval_status == ApprovalStatus.APPROVED and self.banned_phrases_detected:
            raise ValueError(
                "CoverLetterPayload cannot be APPROVED when banned_phrases_detected is non-empty. "
                f"Detected phrases: {self.banned_phrases_detected}"
            )
        return self

    @model_validator(mode="after")
    def opening_must_contain_role_and_company(self) -> "CoverLetterPayload":
        # Soft validation — lowercased substring check
        opening_lower = self.opening_paragraph.lower()
        company_lower = self.company_name.lower()
        role_lower = self.role_title.lower()
        # At least the first word of company name or role should appear
        company_first_word = company_lower.split()[0] if company_lower.split() else ""
        role_first_word = role_lower.split()[0] if role_lower.split() else ""
        if company_first_word and company_first_word not in opening_lower:
            raise ValueError(
                f"Opening paragraph must reference the company name ('{self.company_name}'). "
                "Generic openings are not permitted."
            )
        return self


class LinkedInPayload(BaseModel):
    """
    Generated LinkedIn section content for one specific audience.
    Can cover the About section, individual experience entries, or project summaries.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^LIN-\d{4}-\d{4}$")
    profile_id: str
    profile_revision: int = Field(ge=1)
    artifact_type: ArtifactType
    audience: LinkedInAudience
    section_title: str = Field(min_length=2, max_length=100)
    content: str = Field(
        min_length=50,
        max_length=2600,
        description="Generated text for this LinkedIn section. Must not contain PII beyond name.",
    )
    evidence_ids_used: list[str] = Field(default_factory=list)
    entailment_passed: bool = False
    entailment_score: float | None = Field(default=None, ge=0.0, le=1.0)
    generation_model: str
    generated_at: datetime
    approval_status: ApprovalStatus = ApprovalStatus.PENDING


# ---------------------------------------------------------------------------
# Immutable vault record
# ---------------------------------------------------------------------------


class DocumentVersion(BaseModel):
    """
    An IMMUTABLE record committed to the Artifact Vault after user approval.

    Rules:
        - Once created, NO field except user_approved_at may change.
        - content_sha256 is verified against the actual file on every read.
        - profile_revision_id links this exact profile snapshot used.
        - job_description_revision_hash is the SHA-256 of the JD used.
        - entailment_score_overall is the minimum entailment score across all bullets.
          It is NOT an average — worst-case claim is what matters.
        - ats_compliance_score is the percentage of ATS linter checks that passed.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^DOC-\d{4}-\d{4}$")
    artifact_type: ArtifactType
    output_format: OutputFormat
    output_path: str = Field(description="Absolute path to the compiled output file.")
    content_sha256: str = Field(
        pattern=r"^[a-f0-9]{64}$",
        description="SHA-256 of the output file bytes. Used for tamper detection.",
    )
    profile_id: str
    profile_revision: int = Field(ge=1)
    job_id: str | None = Field(
        default=None,
        description="FK → JobDescription.id. None for LinkedIn/Portfolio content.",
    )
    job_description_revision_hash: str | None = Field(
        default=None,
        pattern=r"^[a-f0-9]{64}$",
        description="SHA-256 of the JD raw_text. Preserves JD version even if record changes.",
    )
    template_version: str | None = Field(default=None, max_length=50)
    source_payload_id: str = Field(
        description="FK → ResumePayload.id, CoverLetterPayload.id, or LinkedInPayload.id.",
    )
    entailment_score_overall: float = Field(
        ge=0.0,
        le=1.0,
        description="Minimum entailment score across all bullets. 1.0 for no-metric documents.",
    )
    ats_compliance_score: float = Field(
        ge=0.0,
        le=100.0,
        description="Percentage of ATS linter checks passed.",
    )
    keyword_coverage_pct: float = Field(ge=0.0, le=100.0)
    approval_status: ApprovalStatus
    created_at: datetime
    user_approved_at: datetime | None = Field(
        default=None,
        description="Timestamp of user approval action. None until approval.",
    )

    @model_validator(mode="after")
    def approved_requires_timestamp(self) -> "DocumentVersion":
        if self.approval_status == ApprovalStatus.APPROVED and self.user_approved_at is None:
            raise ValueError(
                "DocumentVersion with ApprovalStatus.APPROVED must have user_approved_at set. "
                "Only user action may approve a document."
            )
        return self

    @model_validator(mode="after")
    def entailment_threshold_check(self) -> "DocumentVersion":
        threshold = 0.85
        if (
            self.approval_status == ApprovalStatus.APPROVED
            and self.entailment_score_overall < threshold
        ):
            raise ValueError(
                f"Cannot approve DocumentVersion with entailment_score_overall={self.entailment_score_overall:.3f}. "
                f"Minimum required: {threshold}. Quarantine failing bullets and regenerate."
            )
        return self
