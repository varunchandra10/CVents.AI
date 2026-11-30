"""
ingestion.py — CareerForge AI / CVents.AI
Schemas for Ingestion, Provenance Tracking, and Atomic Fact Stores.
Implements Step 1, Step 2, Step 3, and Step 4 of RESUME_PIPELINE_SPEC.md.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional, Tuple
from pydantic import BaseModel, ConfigDict, Field


# ==============================================================================
# Spec Step 1: Manifest Schemas
# ==============================================================================

class ManifestFileItem(BaseModel):
    """Entry in manifest.json for each discovered file."""

    model_config = ConfigDict(strict=True)

    file_id: str = Field(pattern=r"^F\d{2,3}$", description="e.g. F00, F01")
    path: str = Field(description="Relative path from workspace / input root")
    type: Literal["about_me", "project", "jd", "other"]
    sha256: str = Field(min_length=64, max_length=64)
    lines: int = Field(ge=0)
    size_bytes: int = Field(ge=0)
    status: Literal["ok", "empty", "duplicate", "unreadable", "error"]
    details: Optional[str] = None


class Manifest(BaseModel):
    """Output of Spec Step 1 (manifest.json)."""

    model_config = ConfigDict(strict=True)

    files: List[ManifestFileItem]
    created_at: str
    input_root: str
    has_about_me: bool
    has_jd: bool
    project_count: int
    duplicate_count: int = 0
    empty_count: int = 0


# ==============================================================================
# Atomic Fact Schema (Spec Step 2, 4, and Line Provenance)
# ==============================================================================

FactStatus = Literal["completed", "in_progress", "planned", "abandoned", "unclear"]
FactCategory = Literal[
    "contact",
    "target",
    "education",
    "experience",
    "skills",
    "certifications",
    "achievements",
    "problem",
    "built",
    "tech",
    "architecture",
    "decisions_challenges",
    "metrics",
    "links",
    "other",
]


class AtomicFact(BaseModel):
    """
    Atomic unit of truth extracted with strict line-level source provenance.
    Every single bullet or claim in the generated resume must map to one or more fact_ids.
    """

    model_config = ConfigDict(strict=True)

    fact_id: str = Field(description="Unique fact identifier, e.g. P-001 or PR01-003")
    file_id: str = Field(description="FK to ManifestFileItem.file_id, e.g. F00")
    file_path: str = Field(description="Relative path of source file")
    lines: Tuple[int, int] = Field(description="1-indexed [start_line, end_line] in source file")
    excerpt: str = Field(min_length=1, max_length=4000, description="Verbatim text from source lines")
    category: FactCategory
    text: str = Field(description="Cleaned, normalized statement of the fact")
    status: FactStatus = "completed"
    normalized_date: Optional[str] = None
    metric_value: Optional[float] = None
    metric_unit: Optional[str] = None
    metric_baseline: Optional[str] = None
    metric_condition: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


# ==============================================================================
# Spec Step 2: Profile Schemas
# ==============================================================================

class ProfileContact(BaseModel):
    model_config = ConfigDict(strict=True)

    name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    github_url: Optional[str] = None
    linkedin_url: Optional[str] = None
    portfolio_url: Optional[str] = None
    orcid: Optional[str] = None


class ProfileEducation(BaseModel):
    model_config = ConfigDict(strict=True)

    degree: str
    institution: str
    start_year: Optional[int] = None
    end_year: Optional[int] = None
    period_str: Optional[str] = None
    score: Optional[str] = None
    location: Optional[str] = None
    fact_ids: List[str] = Field(default_factory=list)


class ProfileExperience(BaseModel):
    model_config = ConfigDict(strict=True)

    title: str
    organization: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    location: Optional[str] = None
    bullets: List[str] = Field(default_factory=list)
    fact_ids: List[str] = Field(default_factory=list)


class ProfileData(BaseModel):
    """Output of Spec Step 2 (profile.json)."""

    model_config = ConfigDict(strict=True)

    contact: ProfileContact
    target_role: Optional[str] = None
    target_country: Optional[str] = None
    career_level: Optional[str] = None
    career_objective: Optional[str] = None
    education: List[ProfileEducation] = Field(default_factory=list)
    experience: List[ProfileExperience] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    achievements: List[str] = Field(default_factory=list)
    fact_ids: List[str] = Field(default_factory=list)
    file_id: str = "F00"
    source_file: str = "about_me.md"


# ==============================================================================
# Spec Step 3: Job Description Breakdown
# ==============================================================================

RequirementClass = Literal["must_have", "responsibility", "preferred", "soft_skill"]
RequirementLogic = Literal["single", "any_of", "all_of"]


class JDRequirement(BaseModel):
    """Atomic requirement extracted from JD with weight and logic."""

    model_config = ConfigDict(strict=True)

    req_id: str = Field(description="e.g. R01")
    text: str = Field(description="Atomic requirement text")
    class_type: RequirementClass
    weight: float = Field(ge=0.0)
    logic: RequirementLogic = "single"
    keywords: List[str] = Field(default_factory=list)
    aliases: List[str] = Field(default_factory=list)
    source_excerpt: str = Field(description="Exact excerpt found in JD text")


class JDBreakdown(BaseModel):
    """Output of Spec Step 3 (jd.json)."""

    model_config = ConfigDict(strict=True)

    title: str
    seniority: Optional[str] = None
    domain: Optional[str] = None
    location: Optional[str] = None
    constraints: Dict[str, Any] = Field(default_factory=lambda: {"file_type": None, "max_pages": 1})
    requirements: List[JDRequirement] = Field(default_factory=list)
    eligibility: List[str] = Field(default_factory=list)
    file_id: Optional[str] = None
    source_file: Optional[str] = None


# ==============================================================================
# Spec Step 4: Project Fact Store
# ==============================================================================

LinkType = Literal["repo", "live", "demo", "docs", "other"]


class ProjectTechUsage(BaseModel):
    model_config = ConfigDict(strict=True)

    name: str
    usage: str
    fact_ids: List[str] = Field(default_factory=list)


class ProjectLink(BaseModel):
    model_config = ConfigDict(strict=True)

    type: LinkType
    url: str
    fact_id: str


class ProjectFactRecord(BaseModel):
    """Output of Spec Step 4 (projects/<project_id>.json)."""

    model_config = ConfigDict(strict=True)

    project_id: str = Field(description="e.g. PR01")
    file_id: str = Field(description="e.g. F01")
    source_file: str
    title: str
    dates: Optional[str] = None
    status: FactStatus = "completed"
    problem: Optional[str] = None
    what_built: Optional[str] = None
    tech: List[ProjectTechUsage] = Field(default_factory=list)
    architecture: Optional[str] = None
    decisions_challenges: List[str] = Field(default_factory=list)
    results_metrics: List[str] = Field(default_factory=list)
    planned: List[str] = Field(default_factory=list)
    links: List[ProjectLink] = Field(default_factory=list)
    fact_ids: List[str] = Field(default_factory=list)
    conflicts: List[str] = Field(default_factory=list)
    coverage: Dict[str, int] = Field(default_factory=lambda: {"headings_total": 0, "headings_processed": 0})


# ==============================================================================
# Unified Facts Store (Merged facts.json)
# ==============================================================================

class FactsStore(BaseModel):
    """The master fact repository (facts.json) combining profile and all projects."""

    model_config = ConfigDict(strict=True)

    facts: Dict[str, AtomicFact] = Field(default_factory=dict)
    by_file: Dict[str, List[str]] = Field(default_factory=dict)
    by_category: Dict[str, List[str]] = Field(default_factory=dict)
    by_status: Dict[str, List[str]] = Field(default_factory=dict)
    created_at: str

    def add_fact(self, fact: AtomicFact) -> None:
        if fact.fact_id in self.facts:
            raise ValueError(f"Duplicate fact_id '{fact.fact_id}' detected during facts merge.")
        self.facts[fact.fact_id] = fact
        self.by_file.setdefault(fact.file_id, []).append(fact.fact_id)
        self.by_category.setdefault(fact.category, []).append(fact.fact_id)
        self.by_status.setdefault(fact.status, []).append(fact.fact_id)

    def get_fact(self, fact_id: str) -> Optional[AtomicFact]:
        return self.facts.get(fact_id)


# ==============================================================================
# Bullet Provenance Resolution Result
# ==============================================================================

class BulletProvenance(BaseModel):
    """Result of mapping a generated bullet point to exact source lines."""

    model_config = ConfigDict(strict=True)

    bullet_id: str
    bullet_text: str
    is_supported: bool
    cited_fact_ids: List[str]
    matched_facts: List[AtomicFact] = Field(default_factory=list)
    primary_source_file: Optional[str] = None
    line_numbers: List[Tuple[int, int]] = Field(default_factory=list)
    has_planned_or_abandoned_claims: bool = False
    verification_error: Optional[str] = None
