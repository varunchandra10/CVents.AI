"""
profile.py — CareerForge AI
Schema: CareerProfile and all constituent domain models.

The CareerProfile is the Single Source of Verifiable Truth (SSVT).
Every field that could be used in a generated document MUST have
at least one supporting evidence_ids entry pointing to a verified EvidenceNode.

Design rules:
    - evidence_ids lists are NEVER empty on VERIFIED or USER_CONFIRMED entities.
    - Proficiency levels are NEVER inferred by the LLM. They are either:
        a) Left as None (unknown), or
        b) Set explicitly by the user via UI/CLI.
    - profile_revision is bumped every time the user confirms a change.
      Old revisions are retained for Application Tracker integrity.

Dependency graph position: imports from evidence.py only.
"""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field, model_validator

from backend.schemas.evidence import VerificationStatus


# ---------------------------------------------------------------------------
# Enumerations
# ---------------------------------------------------------------------------


class CareerLevel(str, Enum):
    """
    The user's current career stage.
    Affects resume template selection and section ordering.
    """

    STUDENT = "student"                     # Currently enrolled
    RECENT_GRADUATE = "recent_graduate"     # Graduated within 24 months
    EARLY_CAREER = "early_career"           # 0–3 years industry experience
    MID_CAREER = "mid_career"              # 3+ years industry experience


class SkillCategory(str, Enum):
    """High-level category for grouping skills in the resume skills section."""

    PROGRAMMING_LANGUAGE = "programming_language"
    FRAMEWORK_LIBRARY = "framework_library"
    DATABASE = "database"
    CLOUD_DEVOPS = "cloud_devops"
    MACHINE_LEARNING = "machine_learning"
    DATA_ENGINEERING = "data_engineering"
    TOOLS_PLATFORMS = "tools_platforms"
    SOFT_SKILL = "soft_skill"
    DOMAIN_KNOWLEDGE = "domain_knowledge"
    OTHER = "other"


class SkillProficiency(str, Enum):
    """
    Self-assessed proficiency level. Must ONLY be set by explicit user confirmation.
    The LLM is prohibited from assigning a proficiency level autonomously.
    """

    BEGINNER = "beginner"           # Familiar; used in coursework or small personal projects
    INTERMEDIATE = "intermediate"   # Used in real projects; can work independently
    PROFICIENT = "proficient"       # Production usage; comfortable in complex scenarios
    EXPERT = "expert"               # Deep knowledge; can teach others; published/recognized


class ProjectCategory(str, Enum):
    WEB_DEVELOPMENT = "web_development"
    MACHINE_LEARNING = "machine_learning"
    DATA_ENGINEERING = "data_engineering"
    SYSTEMS = "systems"
    MOBILE = "mobile"
    RESEARCH = "research"
    OPEN_SOURCE = "open_source"
    ACADEMIC = "academic"
    OTHER = "other"


class EducationStatus(str, Enum):
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    DEFERRED = "deferred"
    DROPPED = "dropped"


class PublicationStatus(str, Enum):
    IN_PREPARATION = "in_preparation"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    ACCEPTED = "accepted"
    PUBLISHED = "published"
    REJECTED = "rejected"


# ---------------------------------------------------------------------------
# Sub-models (components of CareerProfile)
# ---------------------------------------------------------------------------


class Skill(BaseModel):
    """
    A single verified skill in the career profile.

    Critical rule: evidence_ids MUST be non-empty when
    verification_status is VERIFIED or USER_CONFIRMED.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^SKL-\d{4}-\d{4}$")
    canonical_name: str = Field(
        min_length=1,
        max_length=100,
        description="Normalized canonical name from canonical_skills.json (e.g., 'TensorFlow', not 'tf').",
    )
    display_name: str = Field(
        min_length=1,
        max_length=100,
        description="User-facing name exactly as it should appear in generated documents.",
    )
    category: SkillCategory
    proficiency: SkillProficiency | None = Field(
        default=None,
        description="NEVER set by LLM. Only set by explicit user action in the UI.",
    )
    years_experience: float | None = Field(
        default=None,
        ge=0.0,
        le=50.0,
        description="Self-reported years. Never inferred by LLM. User-confirmed only.",
    )
    evidence_ids: list[str] = Field(
        default_factory=list,
        description="List of EvidenceNode IDs that support this skill claim.",
    )
    verification_status: VerificationStatus = VerificationStatus.NEEDS_REVIEW
    is_user_confirmed: bool = False
    created_at: datetime
    last_verified_at: datetime | None = None

    @model_validator(mode="after")
    def evidence_required_when_confirmed(self) -> "Skill":
        confirmed = {VerificationStatus.VERIFIED, VerificationStatus.USER_CONFIRMED}
        if self.verification_status in confirmed and not self.evidence_ids:
            raise ValueError(
                f"Skill '{self.canonical_name}' has status {self.verification_status} "
                "but has no linked evidence_ids. Every verified skill must cite evidence."
            )
        return self


class Education(BaseModel):
    """An academic qualification."""

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^EDU-\d{4}-\d{4}$")
    degree: str = Field(min_length=2, max_length=200)
    specialization: str | None = Field(default=None, max_length=200)
    institution: str = Field(min_length=2, max_length=300)
    institution_location: str | None = Field(default=None, max_length=200)
    start_date: date
    end_date: date | None = Field(
        default=None,
        description="None if status is IN_PROGRESS.",
    )
    status: EducationStatus
    cgpa: float | None = Field(
        default=None,
        ge=0.0,
        le=10.0,
        description="CGPA on a 10-point scale. None if not applicable or not user-confirmed.",
    )
    cgpa_scale: float = Field(
        default=10.0,
        ge=4.0,
        le=10.0,
        description="The scale used (4.0 or 10.0). Required to interpret cgpa correctly.",
    )
    relevant_coursework: list[str] = Field(
        default_factory=list,
        description="Course names relevant to target roles. Max 10 items.",
        max_length=10,
    )
    evidence_ids: list[str] = Field(default_factory=list)
    verification_status: VerificationStatus = VerificationStatus.NEEDS_REVIEW

    @model_validator(mode="after")
    def end_date_required_if_completed(self) -> "Education":
        if self.status == EducationStatus.COMPLETED and self.end_date is None:
            raise ValueError("end_date is required when education status is COMPLETED.")
        return self

    @model_validator(mode="after")
    def end_date_after_start(self) -> "Education":
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("end_date must be on or after start_date.")
        return self


class ProjectBullet(BaseModel):
    """
    A single achievement or contribution bullet point within a project.
    Every bullet MUST cite exactly one primary evidence node.
    Metric claims require a separate metric_evidence_id.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^BLT-\d{4}-\d{4}$")
    text: str = Field(
        min_length=20,
        max_length=250,
        description="The final, human-readable bullet text. No trailing period.",
    )
    primary_evidence_id: str = Field(
        description="REQUIRED: The EvidenceNode that supports the main claim of this bullet.",
    )
    action_verb: str = Field(
        min_length=2,
        max_length=30,
        description="The leading action verb (e.g., 'Architected', 'Reduced', 'Developed').",
    )
    contains_metric: bool = False
    metric_value: str | None = Field(
        default=None,
        max_length=50,
        description="The numeric metric if present (e.g., '40%', '10k req/s'). None if no metric.",
    )
    metric_evidence_id: str | None = Field(
        default=None,
        description="REQUIRED if contains_metric=True. EvidenceNode supporting the metric claim.",
    )
    entailment_score: float | None = Field(
        default=None,
        ge=0.0,
        le=1.0,
        description="NLI entailment P(entailment) score from post-flight guardrail. Set after validation.",
    )

    @model_validator(mode="after")
    def metric_evidence_required(self) -> "ProjectBullet":
        if self.contains_metric and self.metric_evidence_id is None:
            raise ValueError(
                f"Bullet contains a metric ('{self.metric_value}') but metric_evidence_id is None. "
                "Every metric claim must cite a specific evidence node."
            )
        return self


class Project(BaseModel):
    """A technical project — academic, personal, open-source, or professional."""

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^PRJ-\d{4}-\d{4}$")
    title: str = Field(min_length=2, max_length=200)
    category: ProjectCategory
    problem_statement: str | None = Field(default=None, max_length=1000)
    technical_approach: str | None = Field(default=None, max_length=2000)
    architecture_summary: str | None = Field(default=None, max_length=1000)
    technologies: list[str] = Field(
        default_factory=list,
        description="Canonical technology names. Each must have an evidence_id backing it.",
    )
    individual_contribution: str | None = Field(
        default=None,
        max_length=1000,
        description="What the user specifically did. Distinct from team achievements.",
    )
    team_size: int | None = Field(default=None, ge=1)
    is_team_project: bool = False
    challenges: str | None = Field(default=None, max_length=1000)
    outcomes: str | None = Field(default=None, max_length=1000)
    repo_url: str | None = Field(default=None, max_length=500)
    demo_url: str | None = Field(default=None, max_length=500)
    start_date: date | None = None
    end_date: date | None = None
    is_ongoing: bool = False
    bullets: list[ProjectBullet] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    verification_status: VerificationStatus = VerificationStatus.NEEDS_REVIEW

    @model_validator(mode="after")
    def end_date_or_ongoing(self) -> "Project":
        if self.end_date is None and not self.is_ongoing:
            # Acceptable — many projects have no recorded end date
            pass
        if self.end_date is not None and self.is_ongoing:
            raise ValueError("A project with an end_date cannot be marked is_ongoing=True.")
        return self


class Experience(BaseModel):
    """A work experience entry — internship, part-time, full-time, freelance, research role."""

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^EXP-\d{4}-\d{4}$")
    organization: str = Field(min_length=2, max_length=300)
    role_title: str = Field(min_length=2, max_length=200)
    employment_type: str = Field(
        default="full_time",
        pattern=r"^(full_time|part_time|internship|contract|freelance|research|volunteer)$",
    )
    location: str | None = Field(default=None, max_length=200)
    is_remote: bool = False
    start_date: date
    end_date: date | None = Field(default=None, description="None if currently employed here.")
    is_current: bool = False
    responsibilities: list[str] = Field(
        default_factory=list,
        description="Key responsibilities. Each should be one concise sentence.",
        max_length=15,
    )
    achievements: list[str] = Field(
        default_factory=list,
        description="Quantified or notable achievements. Must have evidence backing.",
        max_length=10,
    )
    technologies_used: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    verification_status: VerificationStatus = VerificationStatus.NEEDS_REVIEW

    @model_validator(mode="after")
    def end_date_required_if_not_current(self) -> "Experience":
        if not self.is_current and self.end_date is None:
            raise ValueError(
                "end_date is required when is_current=False. "
                "Set is_current=True for the current role."
            )
        if self.is_current and self.end_date is not None:
            raise ValueError("end_date must be None when is_current=True.")
        return self


class Research(BaseModel):
    """A research project, academic paper, conference submission, or journal article."""

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^RSH-\d{4}-\d{4}$")
    title: str = Field(min_length=5, max_length=400)
    research_area: str = Field(min_length=2, max_length=200)
    abstract_summary: str | None = Field(default=None, max_length=2000)
    individual_contribution: str | None = Field(
        default=None,
        max_length=1000,
        description="The user's specific contribution to the research. Required if co-authored.",
    )
    co_authors: list[str] = Field(default_factory=list, max_length=20)
    status: PublicationStatus
    venue_name: str | None = Field(
        default=None,
        max_length=300,
        description="Conference name, journal name, or workshop name.",
    )
    venue_year: int | None = Field(default=None, ge=1990, le=2100)
    doi: str | None = Field(default=None, max_length=200)
    arxiv_url: str | None = Field(default=None, max_length=500)
    evidence_ids: list[str] = Field(default_factory=list)
    verification_status: VerificationStatus = VerificationStatus.NEEDS_REVIEW


class ContactInfo(BaseModel):
    """
    Contact and identity information for the career profile.

    Privacy rule: This model is used ONLY for populating resume headers.
    It MUST NEVER appear in log output or telemetry. The PII scrubber
    targets all fields in this model.
    """

    model_config = ConfigDict(strict=True)

    full_name: str = Field(min_length=2, max_length=200)
    email: str = Field(
        max_length=320,
        description="Primary email address for job applications.",
    )
    phone: str | None = Field(
        default=None,
        max_length=30,
        description="Phone number in international format. Optional.",
    )
    location_city: str | None = Field(default=None, max_length=100)
    location_country: str | None = Field(default=None, max_length=100)
    linkedin_url: str | None = Field(default=None, max_length=500)
    github_url: str | None = Field(default=None, max_length=500)
    portfolio_url: str | None = Field(default=None, max_length=500)


class CareerProfile(BaseModel):
    """
    The Single Source of Verifiable Truth (SSVT) for the user's career.

    Every generated document is a TAILORED VIEW of this profile.
    This model is never overwritten by generated content.
    Each user-confirmed change increments profile_revision.
    """

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^PRF-\d{4}-\d{4}$")
    profile_revision: int = Field(
        ge=1,
        description="Monotonically increasing. Increments on every user-confirmed change.",
    )
    career_level: CareerLevel
    contact: ContactInfo
    career_objective: str | None = Field(
        default=None,
        max_length=500,
        description="1–3 sentence statement of career goals and target roles.",
    )
    target_roles: list[str] = Field(
        default_factory=list,
        max_length=10,
        description="Job titles the user is actively targeting.",
    )
    education: list[Education] = Field(default_factory=list)
    skills: list[Skill] = Field(default_factory=list)
    projects: list[Project] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    research: list[Research] = Field(default_factory=list)
    created_at: datetime
    last_modified_at: datetime
    source_document_ids: list[str] = Field(
        default_factory=list,
        description="All SourceDocument IDs that contributed to this profile revision.",
    )

    @property
    def confirmed_skills(self) -> list[Skill]:
        """Return only skills usable in document generation."""
        usable = {VerificationStatus.VERIFIED, VerificationStatus.USER_CONFIRMED}
        return [s for s in self.skills if s.verification_status in usable]

    @property
    def confirmed_projects(self) -> list[Project]:
        usable = {VerificationStatus.VERIFIED, VerificationStatus.USER_CONFIRMED}
        return [p for p in self.projects if p.verification_status in usable]

    @property
    def confirmed_experience(self) -> list[Experience]:
        usable = {VerificationStatus.VERIFIED, VerificationStatus.USER_CONFIRMED}
        return [e for e in self.experience if e.verification_status in usable]
