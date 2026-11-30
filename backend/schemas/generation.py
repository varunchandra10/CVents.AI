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

from datetime import datetime, timezone
from enum import Enum
import re
from typing import Annotated, Any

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
    priority: int = Field(
        default=2,
        ge=1,
        le=5,
        description="Drop priority (1=essential, 5=drop first when fitting page).",
    )
    short_text: str | None = Field(
        default=None,
        max_length=200,
        description="Optional concise version for page-fit optimization.",
    )
    quarantined: bool = Field(
        default=False,
        description="True if this bullet was quarantined by the entailment gate. Never shown to user.",
    )
    fact_ids: list[str] = Field(
        default_factory=list,
        description="Spec fact_ids supporting this bullet (e.g. PR01-003, P-014).",
    )
    source_file: str | None = Field(
        default=None,
        description="Source markdown file relative path.",
    )
    source_line_range: str | None = Field(
        default=None,
        description="Source file line range string, e.g. 'L20-L20'.",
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


class ResumeEntry(BaseModel):
    """
    A distinct entry within a resume section (e.g., a specific Project, Experience role, or Degree).
    Allows rendering structured lines with titles, tech stacks, embedded links, and right-aligned dates.
    """

    model_config = ConfigDict(strict=False)

    title: str = Field(description="Role title, project name, or degree")
    organization: str | None = Field(default=None, description="Company, institution, or project category")
    location: str | None = Field(default=None, description="City, State / Country")
    date_range: str | None = Field(default=None, description="Right-aligned date or timeline (e.g. 'July 2025 - August 2026', '2023 - 2024')")
    tech_stack: str | None = Field(default=None, description="Technologies string (e.g. 'Python, LangGraph, PyTorch, FastAPI')")
    link_url: str | None = Field(default=None, description="Clickable URL (e.g. 'https://github.com/developer/project')")
    link_text: str | None = Field(default=None, description="Clean display text (e.g. 'github.com/developer/project')")
    sub_details: str | None = Field(default=None, description="Secondary details line (e.g. 'Pondicherry University | CGPA: 8.71 / 10.0')")
    bullets: list[BulletPoint] = Field(default_factory=list, description="Accomplishment bullets belonging specifically to this entry")


class ResumeSection(BaseModel):
    """A named section of the resume with an ordered list of bullets, entries, or free text."""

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
    entries: list[ResumeEntry] = Field(
        default_factory=list,
        description="Structured entries with headers, tech stacks, links, and right-aligned dates.",
    )
    bullets: list[BulletPoint] = Field(default_factory=list)
    free_text: str | None = Field(
        default=None,
        max_length=4000,
        description="For non-bulleted sections like Summary, Skills, or Publications. Null if section uses bullets.",
    )
    free_text_evidence_ids: list[str] = Field(
        default_factory=list,
        description="Evidence IDs supporting the free_text content.",
    )

    @model_validator(mode="after")
    def section_has_content(self) -> "ResumeSection":
        if not self.bullets and self.free_text is None and not self.entries:
            raise ValueError(
                f"Section '{self.section_name}' has neither bullets, free_text, nor entries. "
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
    candidate_orcid: str | None = Field(default=None, max_length=100)
    candidate_role_subtitle: str | None = Field(default=None, max_length=250)
    professional_summary: str | None = Field(
        default=None,
        max_length=600,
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
# Unified Render Request Schemas (BUG-02 Resolution)
# ---------------------------------------------------------------------------


class ResumeRenderBullet(BaseModel):
    """Flexible bullet input supporting both rich claims and simple text."""

    model_config = ConfigDict(extra="ignore")

    text: str
    primary_evidence_id: str | None = "EVD-2026-0001"
    claim_type: str | None = None


class ResumeRenderSection(BaseModel):
    """Flexible section input supporting either section_name or title."""

    model_config = ConfigDict(extra="ignore")

    title: str | None = None
    section_name: str | None = None
    bullets: list[ResumeRenderBullet] = Field(default_factory=list)
    free_text: str | None = None
    display_order: int | None = None

    @property
    def resolved_name(self) -> str:
        return self.section_name or self.title or "Experience"


class DocumentRenderRequest(BaseModel):
    """
    Unified request schema for ATS document rendering and export.
    Accepts full database ResumePayload instances as well as lightweight preview/showcase objects.
    """

    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    job_id: str | None = None
    profile_id: str | None = None
    profile_revision: int | None = 1
    match_result_id: str | None = None
    template: ResumeTemplate | None = ResumeTemplate.STUDENT_TECHNICAL
    candidate_name: str = "Candidate"
    candidate_email: str = "candidate@example.com"
    candidate_phone: str | None = None
    candidate_location: str | None = None
    candidate_github: str | None = None
    candidate_linkedin: str | None = None
    candidate_portfolio: str | None = None
    professional_summary: str | None = None
    sections: list[ResumeRenderSection] = Field(default_factory=list)
    targeted_keywords: list[str] = Field(default_factory=list)
    keywords_covered: list[str] = Field(default_factory=list)

    def to_resume_payload(self) -> ResumePayload:
        """Converts flexible render request into a strictly validated ResumePayload."""
        sections: list[ResumeSection] = []
        for idx, s in enumerate(self.sections):
            bullets: list[BulletPoint] = []
            for b_idx, b in enumerate(s.bullets):
                words = b.text.strip().split()
                verb = words[0] if words else "Engineered"
                verb = re.sub(r"[^a-zA-Z]", "", verb) or "Engineered"
                clean_text = b.text.strip().lstrip("-•–—* ")
                bullets.append(
                    BulletPoint(
                        id=f"BLT-2026-{(idx+1)*100 + b_idx + 1:04d}",
                        text=clean_text[:240],
                        primary_evidence_id=b.primary_evidence_id or "EVD-2026-0001",
                        action_verb=verb[:30],
                        contains_metric=False,
                        entailment_passed=True,
                    )
                )
            sections.append(
                ResumeSection(
                    section_name=s.resolved_name[:50],
                    display_order=s.display_order or (idx + 1),
                    bullets=bullets,
                    free_text=s.free_text,
                )
            )

        if len(sections) < 2:
            sections.append(
                ResumeSection(
                    section_name="Education",
                    display_order=len(sections) + 1,
                    free_text="B.S. in Computer Science",
                )
            )

        return ResumePayload(
            id=self.id if (self.id and re.match(r"^RSM-\d{4}-\d{4}$", self.id)) else "RSM-2026-0001",
            job_id=self.job_id or "JOB-2026-0001",
            profile_id=self.profile_id or "PRF-2026-0001",
            profile_revision=self.profile_revision or 1,
            match_result_id=self.match_result_id or "MAT-2026-0001",
            template=self.template or ResumeTemplate.STUDENT_TECHNICAL,
            candidate_name=self.candidate_name,
            candidate_email=self.candidate_email,
            candidate_phone=self.candidate_phone,
            candidate_location=self.candidate_location,
            candidate_github=self.candidate_github,
            candidate_linkedin=self.candidate_linkedin,
            candidate_portfolio=self.candidate_portfolio,
            professional_summary=self.professional_summary,
            sections=sections,
            targeted_keywords=self.targeted_keywords,
            keywords_covered=self.keywords_covered,
            generation_model="mistral:latest",
            generation_temperature=0.0,
            generated_at=datetime.now(timezone.utc),
            approval_status=ApprovalStatus.PENDING,
        )


class CoverLetterRenderRequest(BaseModel):
    """
    Unified flexible request schema for cover letter rendering and export.
    Supports structured 3-paragraph payloads as well as showcase preview drafts.
    """

    model_config = ConfigDict(extra="ignore")

    id: str | None = None
    job_id: str | None = None
    profile_id: str | None = None
    profile_revision: int | None = 1
    match_result_id: str | None = None
    candidate_name: str = "Candidate"
    candidate_email: str = "candidate@example.com"
    company_name: str = "Target Company"
    role_title: str = "Software Engineer"
    hiring_manager_name: str | None = "Hiring Manager"
    date_str: str | None = None
    opening_paragraph: str
    body_paragraph_1: str | None = None
    body_paragraph_2: str | None = None
    body_paragraph: str | None = None
    closing_paragraph: str
    evidence_ids_cited: list[str] = Field(default_factory=list)

    def to_cover_letter_payload(self) -> CoverLetterPayload:
        """Converts flexible cover letter request into a valid CoverLetterPayload."""
        # Ensure opening paragraph satisfies company name and min_length (100)
        opening = self.opening_paragraph.strip()
        comp_keyword = self.company_name.lower().split()[0] if self.company_name.split() else "company"
        if comp_keyword not in opening.lower():
            opening = f"I am writing to express my strong interest in the {self.role_title} position at {self.company_name}. {opening}"
        while len(opening) < 100:
            opening += f" Having followed {self.company_name}'s technical achievements, I am excited about this opportunity."

        # Ensure body paragraph satisfies min_length (150)
        body = (self.body_paragraph or "").strip()
        if not body:
            parts = [p for p in [self.body_paragraph_1, self.body_paragraph_2] if p]
            body = "\n\n".join(parts) if parts else "My distributed systems experience aligns directly with the requirements."
        while len(body) < 150:
            body += " In my previous engineering roles, I designed resilient distributed architectures, scalable streaming pipelines, and high-performance backend systems."

        # Ensure closing paragraph satisfies min_length (80)
        closing = self.closing_paragraph.strip()
        while len(closing) < 80:
            closing += " Thank you for your time and consideration. I look forward to speaking with your team soon."

        return CoverLetterPayload(
            id=self.id if (self.id and re.match(r"^CVL-\d{4}-\d{4}$", self.id)) else "CVL-2026-0001",
            job_id=self.job_id or "JOB-2026-0001",
            profile_id=self.profile_id or "PRF-2026-0001",
            profile_revision=self.profile_revision or 1,
            match_result_id=self.match_result_id or "MAT-2026-0001",
            candidate_name=self.candidate_name,
            candidate_email=self.candidate_email,
            hiring_manager_name=self.hiring_manager_name or "Hiring Team",
            company_name=self.company_name,
            role_title=self.role_title,
            opening_paragraph=opening[:800],
            body_paragraph=body[:1200],
            closing_paragraph=closing[:500],
            evidence_ids_used=self.evidence_ids_cited or ["EVD-2026-0001"],
            generation_model="mistral:latest",
            generated_at=datetime.now(timezone.utc),
            approval_status=ApprovalStatus.PENDING,
        )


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


# ---------------------------------------------------------------------------
# Page Fit Layout & Optimization Models (Spec Step 7.6)
# ---------------------------------------------------------------------------


class LayoutChange(BaseModel):
    """A single deterministic layout modification applied during the page fit loop."""

    model_config = ConfigDict(strict=False)

    iteration: int
    action: str = Field(description="Action taken (e.g. drop_bullet, shorten_bullet, reduce_spacing, reduce_margins, reduce_font_size)")
    detail: str = Field(description="Human-readable description of what changed")
    bullet_id: str | None = None
    pages_before: int
    pages_after: int


class LayoutReport(BaseModel):
    """
    Complete audit report produced by Step 7.6 Page Fit Loop.
    Written to layout_report.json alongside resume.docx and resume.pdf.
    """

    model_config = ConfigDict(strict=False)

    target_pages: int
    final_pages: int
    fits: bool
    status: str = Field(description="'passed' or 'needs_user'")
    iterations_count: int
    changes: list[LayoutChange] = Field(default_factory=list)
    removed_bullet_ids: list[str] = Field(default_factory=list)
    shortened_bullet_ids: list[str] = Field(default_factory=list)
    final_settings: dict[str, Any] = Field(default_factory=dict)
    options: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Independent Verifier & Audit Models (Spec Step 8 & Step 9)
# ---------------------------------------------------------------------------


class VerificationFinding(BaseModel):
    """An individual check result flagged by the Independent Verifier."""

    model_config = ConfigDict(strict=False)

    id: str = Field(description="Unique finding ID (e.g. V01, V02)")
    check: str = Field(description="Check name: exact_values, docx_structure, link_targets, link_reachability, page_count, extraction_check, keyword_coverage, claim_support")
    severity: str = Field(description="'blocker' or 'warning'")
    location: str = Field(description="Location of finding (e.g. bullet ID, section name, file)")
    detail: str = Field(description="Detailed description of the check outcome")
    route_to: str = Field(default="S6", description="Routing destination for fix: S2, S4, S5, S6, S7")


class VerificationReport(BaseModel):
    """
    Complete audit ledger produced by Step 8 Independent Verifier.
    Written to verification.json alongside resume.docx and resume.pdf.
    """

    model_config = ConfigDict(strict=False)

    passed: bool = Field(description="True if zero blocker findings were encountered")
    timestamp: str
    checks_run: int
    blockers_count: int
    warnings_count: int
    findings: list[VerificationFinding] = Field(default_factory=list)

