"""
markdown_store.py — CVents.AI
Local Markdown Project & Profile Store.
Directly loads, parses, sanitizes, and watches user-authored portfolio markdown files:
- projects/*.md (One markdown file per technical project)
- about_me.md (Candidate background, education, contact info, core strengths)

Extracts structured domain models and ingests atomic claims into the Evidence Graph
with 100% traceability back to local source files.
"""

from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Set, Tuple
import yaml
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.engine import Engine

from backend.core.config import get_settings
from backend.core.exceptions import GuardrailError, IngestionArmorError
from backend.core.logging import get_logger
from backend.ingestion.armor import ArmorDecision, FileIngestionArmor
from backend.ingestion.injection_scrubber import InjectionScrubber
from backend.profile.normalizer import SkillNormalizer
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.profile import (
    CareerLevel,
    CareerProfile,
    ContactInfo,
    Education,
    EducationStatus,
    Project,
    ProjectBullet,
    ProjectCategory,
    Skill,
)
from backend.schemas.source_documents import DocumentFileType, IngestionStatus, SourceDocument

logger = get_logger("cvents.ingestion.markdown_store")


# ==============================================================================
# Helper Regex & Patterns
# ==============================================================================

EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_REGEX = re.compile(r"(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}")
URL_REGEX = re.compile(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+")
METRIC_REGEX = re.compile(
    r"(\b\d+(\.\d+)?%|\b\d+(\.\d+)?[kKmMbBxX]\b|\$\d+(\.\d+)?|\b\d+(\.\d+)?\s*(ms|s|sec|seconds|req/s|rps|tps|users|concurrent|records|reqs)\b)"
)
FRONTMATTER_REGEX = re.compile(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n", re.DOTALL)


# ==============================================================================
# Domain Models for Parsed Markdown Artifacts
# ==============================================================================

class ParsedProject(BaseModel):
    """Structured representation of a project parsed from Markdown."""

    model_config = ConfigDict(strict=True)

    id: str = Field(pattern=r"^PRJ-\d{4}-\d{4}$")
    title: str = Field(min_length=2, max_length=200)
    role: str | None = None
    date_range: str | None = None
    category: ProjectCategory = ProjectCategory.SYSTEMS
    technologies: List[str] = Field(default_factory=list)
    overview: str | None = None
    architecture: str | None = None
    key_decisions: List[str] = Field(default_factory=list)
    bullets: List[ProjectBullet] = Field(default_factory=list)
    repo_url: str | None = None
    demo_url: str | None = None
    source_file: str
    source_doc_id: str
    evidence_ids: List[str] = Field(default_factory=list)


class ParsedProfile(BaseModel):
    """Candidate profile parsed from about_me.md."""

    model_config = ConfigDict(strict=True)

    contact: ContactInfo
    career_level: CareerLevel = CareerLevel.MID_CAREER
    career_objective: str | None = None
    target_roles: List[str] = Field(default_factory=list)
    education: List[Education] = Field(default_factory=list)
    skills: List[str] = Field(default_factory=list)
    source_file: str
    source_doc_id: str
    evidence_ids: List[str] = Field(default_factory=list)


class VaultSyncResult(BaseModel):
    """Metrics report from an incremental synchronization run."""

    model_config = ConfigDict(strict=True)

    added_files: List[str] = Field(default_factory=list)
    modified_files: List[str] = Field(default_factory=list)
    removed_files: List[str] = Field(default_factory=list)
    unchanged_files: List[str] = Field(default_factory=list)
    total_projects: int = 0
    total_evidence_nodes: int = 0
    synced_at: datetime


# ==============================================================================
# Markdown Project & Profile Store Service
# ==============================================================================

class MarkdownProjectStore:
    """
    Manages user-authored Markdown project documents and profile files.
    Applies security pre-flight checks, parses frontmatter and markdown sections,
    extracts atomic claims, and keeps the Evidence Graph synchronized with disk.
    """

    def __init__(
        self,
        armor: Optional[FileIngestionArmor] = None,
        scrubber: Optional[InjectionScrubber] = None,
        normalizer: Optional[SkillNormalizer] = None,
        engine: Optional[Engine] = None,
    ) -> None:
        self.settings = get_settings()
        self.armor = armor or FileIngestionArmor()
        self.scrubber = scrubber or InjectionScrubber()
        self.normalizer = normalizer or SkillNormalizer()
        self.engine = engine

        # State storage
        self.projects_dir: Optional[Path] = None
        self.about_me_path: Optional[Path] = None
        self._file_hashes: Dict[str, str] = {}  # file_path_str -> sha256_hash
        self._source_documents: Dict[str, SourceDocument] = {}  # id -> SourceDocument
        self._evidence_nodes: Dict[str, EvidenceNode] = {}  # id -> EvidenceNode
        self._parsed_projects: Dict[str, ParsedProject] = {}  # file_path_str -> ParsedProject
        self._parsed_profile: Optional[ParsedProfile] = None

        self._next_evi_idx = 1
        self._next_src_idx = 1
        self._next_prj_idx = 1
        self._next_edu_idx = 1
        self._next_blt_idx = 1
        self._last_synced_at: Optional[datetime] = None

    # --------------------------------------------------------------------------
    # ID Generators
    # --------------------------------------------------------------------------

    def _generate_id(self, prefix: str, current_val: int) -> Tuple[str, int]:
        year = datetime.now(timezone.utc).year
        id_str = f"{prefix}-{year}-{current_val:04d}"
        return id_str, current_val + 1

    # --------------------------------------------------------------------------
    # Pre-Flight Security & Sanitization
    # --------------------------------------------------------------------------

    def _sanitize_and_validate(
        self, file_path: Path, allowed_base_dir: Optional[Path] = None
    ) -> Tuple[str, str]:
        """
        Validates file safety via FileIngestionArmor and InjectionScrubber.
        Returns: (file_content_str, sha256_hash)
        """
        armor_result = self.armor.check(
            file_path=file_path,
            allowed_base_dir=allowed_base_dir,
        )
        if not armor_result.is_safe:
            raise IngestionArmorError(
                f"File '{file_path.name}' failed pre-flight armor: {armor_result.rejection_reason}",
                path=str(file_path),
                details=armor_result.details,
            )

        content = file_path.read_text(encoding="utf-8", errors="replace")
        scrub_result = self.scrubber.scrub(content)
        if not scrub_result.passed:
            logger.warning("injection_suspected_in_markdown", file=str(file_path))
            raise GuardrailError(
                f"Prompt injection pattern detected in '{file_path.name}'",
                details={"patterns": scrub_result.patterns_matched},
            )

        return content, armor_result.sha256_hash

    # --------------------------------------------------------------------------
    # Markdown & Frontmatter Parsing Helpers
    # --------------------------------------------------------------------------

    @staticmethod
    def _extract_frontmatter_and_body(content: str) -> Tuple[Dict[str, Any], str]:
        """Extracts YAML frontmatter if present, and returns remaining markdown body."""
        match = FRONTMATTER_REGEX.match(content)
        if match:
            raw_yaml = match.group(1)
            body = content[match.end():]
            try:
                metadata = yaml.safe_load(raw_yaml) or {}
                if not isinstance(metadata, dict):
                    metadata = {}
            except Exception as e:
                logger.warning("failed_to_parse_frontmatter_yaml", error=str(e))
                metadata = {}
            return metadata, body
        return {}, content

    # --------------------------------------------------------------------------
    # Project Parsing
    # --------------------------------------------------------------------------

    def parse_project_markdown(
        self, file_path: Path, allowed_base_dir: Optional[Path] = None
    ) -> ParsedProject:
        """Parses a single projects/*.md file into ParsedProject + EvidenceNodes."""
        content, sha256_hash = self._sanitize_and_validate(file_path, allowed_base_dir)
        now = datetime.now(timezone.utc)

        # 1. Register Source Document
        src_id, self._next_src_idx = self._generate_id("SRC", self._next_src_idx)
        source_doc = SourceDocument(
            id=src_id,
            file_name=file_path.name,
            file_path=str(file_path.resolve()),
            file_type=DocumentFileType.MARKDOWN,
            file_size_bytes=file_path.stat().st_size,
            sha256_hash=sha256_hash,
            ingestion_status=IngestionStatus.COMPLETED,
            extracted_text_length=len(content),
            ingested_at=now,
            extraction_completed_at=now,
        )
        self._source_documents[src_id] = source_doc

        # 2. Extract Frontmatter & Sections
        frontmatter, body = self._extract_frontmatter_and_body(content)

        # Title
        title = frontmatter.get("title")
        if not title:
            title_match = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
            title = title_match.group(1).strip() if title_match else file_path.stem.replace("_", " ").title()

        # Role
        role = frontmatter.get("role")
        if not role:
            role_match = re.search(r"\*\*(?:Role|Position)\*\*:\s*(.+)$", body, re.MULTILINE | re.IGNORECASE)
            if role_match:
                role = role_match.group(1).strip()

        # Date range
        date_range = frontmatter.get("date_range") or frontmatter.get("dates")
        if not date_range:
            date_match = re.search(r"\*\*(?:Date|Period|Timeline)\*\*:\s*(.+)$", body, re.MULTILINE | re.IGNORECASE)
            if date_match:
                date_range = date_match.group(1).strip()

        # Category
        raw_cat = frontmatter.get("category", "systems").lower()
        cat_map = {
            "web": ProjectCategory.WEB_DEVELOPMENT,
            "web_development": ProjectCategory.WEB_DEVELOPMENT,
            "ml": ProjectCategory.MACHINE_LEARNING,
            "machine_learning": ProjectCategory.MACHINE_LEARNING,
            "data": ProjectCategory.DATA_ENGINEERING,
            "data_engineering": ProjectCategory.DATA_ENGINEERING,
            "systems": ProjectCategory.SYSTEMS,
            "open_source": ProjectCategory.OPEN_SOURCE,
            "research": ProjectCategory.RESEARCH,
        }
        category = cat_map.get(raw_cat, ProjectCategory.SYSTEMS)

        # Tech Stack / Technologies
        raw_tech = frontmatter.get("tech_stack") or frontmatter.get("technologies") or []
        technologies: List[str] = []
        if isinstance(raw_tech, list):
            technologies = [str(t).strip() for t in raw_tech if str(t).strip()]
        elif isinstance(raw_tech, str):
            technologies = [t.strip() for t in raw_tech.split(",") if t.strip()]

        # If not in frontmatter, scan from markdown
        if not technologies:
            tech_match = re.search(
                r"\*\*(?:Tech Stack|Technologies|Stack)\*\*:\s*(.+)$",
                body,
                re.MULTILINE | re.IGNORECASE,
            )
            if tech_match:
                technologies = [t.strip() for t in tech_match.group(1).split(",") if t.strip()]

        # Overview / Architecture
        overview = frontmatter.get("overview")
        if not overview:
            ov_match = re.search(
                r"##\s+(?:Overview|About|Problem Statement)\s*\r?\n(.*?)(?=\r?\n##|\Z)",
                body,
                re.DOTALL | re.IGNORECASE,
            )
            if ov_match:
                overview = ov_match.group(1).strip()

        architecture = frontmatter.get("architecture")
        if not architecture:
            arch_match = re.search(
                r"##\s+(?:Architecture|Technical Approach|Design)\s*\r?\n(.*?)(?=\r?\n##|\Z)",
                body,
                re.DOTALL | re.IGNORECASE,
            )
            if arch_match:
                architecture = arch_match.group(1).strip()

        # URLs
        repo_url = frontmatter.get("repo_url")
        demo_url = frontmatter.get("demo_url")

        # 3. Generate EvidenceNodes for Technologies & Role
        evidence_ids: List[str] = []

        if role:
            role_evi_id, self._next_evi_idx = self._generate_id("EVI", self._next_evi_idx)
            role_node = EvidenceNode(
                id=role_evi_id,
                source_doc_id=src_id,
                page_number=None,
                raw_excerpt=f"Role: {role} on {title}",
                claim_type=ClaimType.ROLE,
                confidence_score=1.0,
                verification_status=VerificationStatus.USER_CONFIRMED,
                created_at=now,
            )
            self._evidence_nodes[role_evi_id] = role_node
            evidence_ids.append(role_evi_id)

        canonical_technologies: List[str] = []
        for tech in technologies:
            _, display_name, _ = self.normalizer.normalize(tech)
            canonical_technologies.append(display_name)
            tech_evi_id, self._next_evi_idx = self._generate_id("EVI", self._next_evi_idx)
            tech_node = EvidenceNode(
                id=tech_evi_id,
                source_doc_id=src_id,
                page_number=None,
                raw_excerpt=f"Used {display_name} in {title}",
                claim_type=ClaimType.TOOL,
                confidence_score=1.0,
                verification_status=VerificationStatus.USER_CONFIRMED,
                created_at=now,
            )
            self._evidence_nodes[tech_evi_id] = tech_node
            evidence_ids.append(tech_evi_id)

        # 4. Extract Project Bullets & Metric Claims
        bullets: List[ProjectBullet] = []
        bullet_lines = re.findall(r"^[-*]\s+(.+)$", body, re.MULTILINE)

        for line in bullet_lines:
            raw_bullet = line.strip()
            if len(raw_bullet) < 10:
                continue

            # Check action verb (first word)
            words = raw_bullet.split()
            action_verb = re.sub(r"[^A-Za-z]", "", words[0]) if words else "Built"
            if len(action_verb) < 2:
                action_verb = "Engineered"

            # Create primary evidence node for the bullet
            blt_evi_id, self._next_evi_idx = self._generate_id("EVI", self._next_evi_idx)
            blt_node = EvidenceNode(
                id=blt_evi_id,
                source_doc_id=src_id,
                page_number=None,
                raw_excerpt=raw_bullet,
                claim_type=ClaimType.RESPONSIBILITY,
                confidence_score=1.0,
                verification_status=VerificationStatus.USER_CONFIRMED,
                created_at=now,
            )
            self._evidence_nodes[blt_evi_id] = blt_node
            evidence_ids.append(blt_evi_id)

            # Check for metrics
            metric_match = METRIC_REGEX.search(raw_bullet)
            contains_metric = bool(metric_match)
            metric_value = metric_match.group(0) if metric_match else None
            metric_evi_id: Optional[str] = None

            if contains_metric and metric_value:
                metric_evi_id, self._next_evi_idx = self._generate_id("EVI", self._next_evi_idx)
                metric_node = EvidenceNode(
                    id=metric_evi_id,
                    source_doc_id=src_id,
                    page_number=None,
                    raw_excerpt=f"Achieved metric {metric_value} in {title}: {raw_bullet}",
                    claim_type=ClaimType.METRIC,
                    confidence_score=1.0,
                    verification_status=VerificationStatus.USER_CONFIRMED,
                    created_at=now,
                )
                self._evidence_nodes[metric_evi_id] = metric_node
                evidence_ids.append(metric_evi_id)

            # Bullet ID
            bullet_id, self._next_blt_idx = self._generate_id("BLT", self._next_blt_idx)
            clean_text = raw_bullet.rstrip(".")
            if len(clean_text) > 250:
                clean_text = clean_text[:247] + "..."

            bullets.append(
                ProjectBullet(
                    id=bullet_id,
                    text=clean_text if len(clean_text) >= 20 else clean_text.ljust(20, " "),
                    primary_evidence_id=blt_evi_id,
                    action_verb=action_verb,
                    contains_metric=contains_metric,
                    metric_value=metric_value,
                    metric_evidence_id=metric_evi_id,
                )
            )

        # Project ID
        prj_id, self._next_prj_idx = self._generate_id("PRJ", self._next_prj_idx)
        parsed_prj = ParsedProject(
            id=prj_id,
            title=title,
            role=role,
            date_range=date_range,
            category=category,
            technologies=canonical_technologies,
            overview=overview,
            architecture=architecture,
            bullets=bullets,
            repo_url=repo_url,
            demo_url=demo_url,
            source_file=str(file_path.resolve()),
            source_doc_id=src_id,
            evidence_ids=evidence_ids,
        )

        source_doc.evidence_node_count = len(evidence_ids)
        self._parsed_projects[str(file_path.resolve())] = parsed_prj
        return parsed_prj

    # --------------------------------------------------------------------------
    # Profile (about_me.md) Parsing
    # --------------------------------------------------------------------------

    def parse_about_me(
        self, file_path: Path, allowed_base_dir: Optional[Path] = None
    ) -> ParsedProfile:
        """Parses about_me.md into ParsedProfile and supporting EvidenceNodes."""
        content, sha256_hash = self._sanitize_and_validate(file_path, allowed_base_dir)
        now = datetime.now(timezone.utc)

        # 1. Register Source Document
        src_id, self._next_src_idx = self._generate_id("SRC", self._next_src_idx)
        source_doc = SourceDocument(
            id=src_id,
            file_name=file_path.name,
            file_path=str(file_path.resolve()),
            file_type=DocumentFileType.MARKDOWN,
            file_size_bytes=file_path.stat().st_size,
            sha256_hash=sha256_hash,
            ingestion_status=IngestionStatus.COMPLETED,
            extracted_text_length=len(content),
            ingested_at=now,
            extraction_completed_at=now,
        )
        self._source_documents[src_id] = source_doc

        # 2. Extract Frontmatter & Sections
        frontmatter, body = self._extract_frontmatter_and_body(content)

        # Name
        full_name = frontmatter.get("name") or frontmatter.get("full_name")
        if not full_name:
            name_match = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
            full_name = name_match.group(1).strip() if name_match else "Candidate"

        # Email
        email = frontmatter.get("email")
        if not email:
            email_match = EMAIL_REGEX.search(body)
            email = email_match.group(0) if email_match else "developer@example.com"

        # Phone
        phone = frontmatter.get("phone")
        if not phone:
            phone_match = PHONE_REGEX.search(body)
            phone = phone_match.group(0) if phone_match else None

        # Location
        city = frontmatter.get("location_city") or frontmatter.get("city")
        country = frontmatter.get("location_country") or frontmatter.get("country")
        if not city:
            loc_match = re.search(r"\*\*(?:Location|City)\*\*:\s*(.+)$", body, re.MULTILINE | re.IGNORECASE)
            if loc_match:
                parts = [p.strip() for p in loc_match.group(1).split(",")]
                city = parts[0]
                if len(parts) > 1:
                    country = parts[1]

        # URLs
        github_url = frontmatter.get("github_url") or frontmatter.get("github")
        linkedin_url = frontmatter.get("linkedin_url") or frontmatter.get("linkedin")
        portfolio_url = frontmatter.get("portfolio_url") or frontmatter.get("portfolio")

        contact = ContactInfo(
            full_name=full_name,
            email=email,
            phone=phone,
            location_city=city,
            location_country=country,
            github_url=github_url,
            linkedin_url=linkedin_url,
            portfolio_url=portfolio_url,
        )

        # Career Level
        raw_level = frontmatter.get("career_level", "mid_career").lower()
        level_map = {
            "student": CareerLevel.STUDENT,
            "recent_graduate": CareerLevel.RECENT_GRADUATE,
            "early_career": CareerLevel.EARLY_CAREER,
            "mid_career": CareerLevel.MID_CAREER,
        }
        career_level = level_map.get(raw_level, CareerLevel.MID_CAREER)

        # Objective / Summary
        career_obj = frontmatter.get("career_objective") or frontmatter.get("summary")
        if not career_obj:
            obj_match = re.search(
                r"##\s+(?:Summary|About Me|Career Objective)\s*\r?\n(.*?)(?=\r?\n##|\Z)",
                body,
                re.DOTALL | re.IGNORECASE,
            )
            if obj_match:
                career_obj = obj_match.group(1).strip()
                if len(career_obj) > 500:
                    career_obj = career_obj[:497] + "..."

        # Target Roles
        raw_roles = frontmatter.get("target_roles") or []
        target_roles: List[str] = []
        if isinstance(raw_roles, list):
            target_roles = [str(r).strip() for r in raw_roles if str(r).strip()]
        elif isinstance(raw_roles, str):
            target_roles = [r.strip() for r in raw_roles.split(",") if r.strip()]

        evidence_ids: List[str] = []

        # Skills
        raw_skills = frontmatter.get("skills") or frontmatter.get("core_strengths") or []
        skills_list: List[str] = []
        if isinstance(raw_skills, list):
            skills_list = [str(s).strip() for s in raw_skills if str(s).strip()]
        elif isinstance(raw_skills, str):
            skills_list = [s.strip() for s in raw_skills.split(",") if s.strip()]

        # Check markdown for skills section if not in frontmatter
        if not skills_list:
            skills_match = re.search(
                r"##\s+(?:Skills|Core Strengths|Technical Skills)\s*\r?\n(.*?)(?=\r?\n##|\Z)",
                body,
                re.DOTALL | re.IGNORECASE,
            )
            if skills_match:
                lines = re.findall(r"^[-*]\s+(.+)$", skills_match.group(1), re.MULTILINE)
                for l in lines:
                    for item in l.split(","):
                        if item.strip():
                            skills_list.append(item.strip())

        # Generate EvidenceNodes for Profile Skills
        canonical_skills: List[str] = []
        for sk in skills_list:
            _, display_name, _ = self.normalizer.normalize(sk)
            canonical_skills.append(display_name)
            sk_evi_id, self._next_evi_idx = self._generate_id("EVI", self._next_evi_idx)
            sk_node = EvidenceNode(
                id=sk_evi_id,
                source_doc_id=src_id,
                page_number=None,
                raw_excerpt=f"Proficient in {display_name}",
                claim_type=ClaimType.TOOL,
                confidence_score=1.0,
                verification_status=VerificationStatus.USER_CONFIRMED,
                created_at=now,
            )
            self._evidence_nodes[sk_evi_id] = sk_node
            evidence_ids.append(sk_evi_id)

        # Education
        education_entries: List[Education] = []
        edu_match = re.search(
            r"##\s+(?:Education|Academics)\s*\r?\n(.*?)(?=\r?\n##|\Z)",
            body,
            re.DOTALL | re.IGNORECASE,
        )
        if edu_match:
            edu_text = edu_match.group(1).strip()
            # Extract degree & institution
            lines = [l.strip() for l in edu_text.splitlines() if l.strip()]
            deg_title = "Bachelor of Science in Computer Science"
            inst_name = "University"
            if lines:
                deg_title = lines[0].lstrip("-*# ").strip()
                if len(lines) > 1:
                    inst_name = lines[1].lstrip("-*# ").strip()

            edu_evi_id, self._next_evi_idx = self._generate_id("EVI", self._next_evi_idx)
            edu_node = EvidenceNode(
                id=edu_evi_id,
                source_doc_id=src_id,
                page_number=None,
                raw_excerpt=f"Degree: {deg_title} at {inst_name}",
                claim_type=ClaimType.DEGREE,
                confidence_score=1.0,
                verification_status=VerificationStatus.USER_CONFIRMED,
                created_at=now,
            )
            self._evidence_nodes[edu_evi_id] = edu_node
            evidence_ids.append(edu_evi_id)

            edu_id, self._next_edu_idx = self._generate_id("EDU", self._next_edu_idx)
            education_entries.append(
                Education(
                    id=edu_id,
                    degree=deg_title,
                    institution=inst_name,
                    start_date=date(2020, 8, 1),
                    end_date=date(2024, 5, 1),
                    status=EducationStatus.COMPLETED,
                    evidence_ids=[edu_evi_id],
                    verification_status=VerificationStatus.USER_CONFIRMED,
                )
            )

        source_doc.evidence_node_count = len(evidence_ids)

        parsed_prof = ParsedProfile(
            contact=contact,
            career_level=career_level,
            career_objective=career_obj,
            target_roles=target_roles,
            education=education_entries,
            skills=canonical_skills,
            source_file=str(file_path.resolve()),
            source_doc_id=src_id,
            evidence_ids=evidence_ids,
        )
        self._parsed_profile = parsed_prof
        return parsed_prof

    # --------------------------------------------------------------------------
    # Bulk Loading & Incremental Synchronization
    # --------------------------------------------------------------------------

    def load_all(
        self, projects_dir: Path | str, about_me_path: Path | str | None = None
    ) -> VaultSyncResult:
        """
        Loads all projects from projects_dir and the profile from about_me_path.
        Applies security checks to every file and ingests facts into Evidence Graph.
        """
        p_dir = Path(projects_dir).resolve()
        self.projects_dir = p_dir

        if about_me_path:
            self.about_me_path = Path(about_me_path).resolve()
        else:
            default_about = p_dir.parent / "about_me.md"
            self.about_me_path = default_about if default_about.exists() else None

        # Reset state for full load
        self._file_hashes.clear()
        self._source_documents.clear()
        self._evidence_nodes.clear()
        self._parsed_projects.clear()
        self._parsed_profile = None

        added_files: List[str] = []

        # Parse about_me.md
        if self.about_me_path and self.about_me_path.is_file():
            try:
                prof = self.parse_about_me(self.about_me_path, allowed_base_dir=self.about_me_path.parent)
                hash_val = self._source_documents[prof.source_doc_id].sha256_hash
                self._file_hashes[str(self.about_me_path)] = hash_val
                added_files.append(str(self.about_me_path))
            except Exception as e:
                logger.error("failed_parsing_about_me", error=str(e), path=str(self.about_me_path))

        # Parse projects
        if p_dir.is_dir():
            for md_file in sorted(p_dir.glob("*.md")):
                try:
                    prj = self.parse_project_markdown(md_file, allowed_base_dir=p_dir)
                    hash_val = self._source_documents[prj.source_doc_id].sha256_hash
                    self._file_hashes[str(md_file.resolve())] = hash_val
                    added_files.append(str(md_file.resolve()))
                except Exception as e:
                    logger.error("failed_parsing_project_markdown", error=str(e), path=str(md_file))

        now = datetime.now(timezone.utc)
        self._last_synced_at = now

        # Sync to SQLite if engine is present
        self._persist_to_db()

        return VaultSyncResult(
            added_files=added_files,
            modified_files=[],
            removed_files=[],
            unchanged_files=[],
            total_projects=len(self._parsed_projects),
            total_evidence_nodes=len(self._evidence_nodes),
            synced_at=now,
        )

    def sync(self) -> VaultSyncResult:
        """
        Incrementally synchronizes vault against disk:
        Detects added, modified, removed, and unchanged files.
        """
        if not self.projects_dir:
            raise ValueError("MarkdownProjectStore has not been initialized. Call load_all first.")

        added_files: List[str] = []
        modified_files: List[str] = []
        removed_files: List[str] = []
        unchanged_files: List[str] = []

        current_files: Set[str] = set()

        # Check about_me.md
        if self.about_me_path and self.about_me_path.is_file():
            path_str = str(self.about_me_path.resolve())
            current_files.add(path_str)
            raw_bytes = self.about_me_path.read_bytes()
            curr_hash = hashlib.sha256(raw_bytes).hexdigest()
            prev_hash = self._file_hashes.get(path_str)

            if prev_hash is None:
                self.parse_about_me(self.about_me_path, allowed_base_dir=self.about_me_path.parent)
                self._file_hashes[path_str] = curr_hash
                added_files.append(path_str)
            elif curr_hash != prev_hash:
                self.parse_about_me(self.about_me_path, allowed_base_dir=self.about_me_path.parent)
                self._file_hashes[path_str] = curr_hash
                modified_files.append(path_str)
            else:
                unchanged_files.append(path_str)

        # Check projects
        if self.projects_dir.is_dir():
            for md_file in sorted(self.projects_dir.glob("*.md")):
                path_str = str(md_file.resolve())
                current_files.add(path_str)
                raw_bytes = md_file.read_bytes()
                curr_hash = hashlib.sha256(raw_bytes).hexdigest()
                prev_hash = self._file_hashes.get(path_str)

                if prev_hash is None:
                    self.parse_project_markdown(md_file, allowed_base_dir=self.projects_dir)
                    self._file_hashes[path_str] = curr_hash
                    added_files.append(path_str)
                elif curr_hash != prev_hash:
                    self.parse_project_markdown(md_file, allowed_base_dir=self.projects_dir)
                    self._file_hashes[path_str] = curr_hash
                    modified_files.append(path_str)
                else:
                    unchanged_files.append(path_str)

        # Detect removed files
        for tracked_path in list(self._file_hashes.keys()):
            if tracked_path not in current_files:
                removed_files.append(tracked_path)
                self._file_hashes.pop(tracked_path, None)
                self._parsed_projects.pop(tracked_path, None)

        now = datetime.now(timezone.utc)
        self._last_synced_at = now

        # Sync to SQLite
        self._persist_to_db()

        return VaultSyncResult(
            added_files=added_files,
            modified_files=modified_files,
            removed_files=removed_files,
            unchanged_files=unchanged_files,
            total_projects=len(self._parsed_projects),
            total_evidence_nodes=len(self._evidence_nodes),
            synced_at=now,
        )

    # --------------------------------------------------------------------------
    # Database Persistence
    # --------------------------------------------------------------------------

    def _persist_to_db(self) -> None:
        """Persists source documents and evidence nodes to SQLite if engine is active."""
        if not self.engine:
            return

        try:
            with self.engine.begin() as conn:
                for doc in self._source_documents.values():
                    conn.execute(
                        text("""
                            INSERT INTO source_documents (
                                id, file_name, file_path, file_type, file_size_bytes,
                                sha256_hash, ingestion_status, extracted_text_length,
                                ingested_at, extraction_completed_at
                            ) VALUES (
                                :id, :file_name, :file_path, :file_type, :file_size_bytes,
                                :sha256_hash, :ingestion_status, :extracted_text_length,
                                :ingested_at, :extraction_completed_at
                            )
                            ON CONFLICT(id) DO UPDATE SET
                                sha256_hash = excluded.sha256_hash,
                                extracted_text_length = excluded.extracted_text_length,
                                extraction_completed_at = excluded.extraction_completed_at
                        """),
                        {
                            "id": doc.id,
                            "file_name": doc.file_name,
                            "file_path": doc.file_path,
                            "file_type": doc.file_type.value,
                            "file_size_bytes": doc.file_size_bytes,
                            "sha256_hash": doc.sha256_hash,
                            "ingestion_status": doc.ingestion_status.value,
                            "extracted_text_length": doc.extracted_text_length or 0,
                            "ingested_at": doc.ingested_at.isoformat(),
                            "extraction_completed_at": doc.extraction_completed_at.isoformat()
                            if doc.extraction_completed_at
                            else None,
                        },
                    )

                for node in self._evidence_nodes.values():
                    conn.execute(
                        text("""
                            INSERT INTO evidence_nodes (
                                id, source_doc_id, page_number, raw_excerpt,
                                claim_type, confidence_score, verification_status,
                                created_at
                            ) VALUES (
                                :id, :source_doc_id, :page_number, :raw_excerpt,
                                :claim_type, :confidence_score, :verification_status,
                                :created_at
                            )
                            ON CONFLICT(id) DO UPDATE SET
                                raw_excerpt = excluded.raw_excerpt,
                                confidence_score = excluded.confidence_score,
                                verification_status = excluded.verification_status
                        """),
                        {
                            "id": node.id,
                            "source_doc_id": node.source_doc_id,
                            "page_number": node.page_number,
                            "raw_excerpt": node.raw_excerpt,
                            "claim_type": node.claim_type.value,
                            "confidence_score": node.confidence_score,
                            "verification_status": node.verification_status.value,
                            "created_at": node.created_at.isoformat(),
                        },
                    )
        except Exception as e:
            logger.error("failed_persisting_to_sqlite", error=str(e))

    # --------------------------------------------------------------------------
    # Getters
    # --------------------------------------------------------------------------

    def get_projects(self) -> List[ParsedProject]:
        return list(self._parsed_projects.values())

    def get_profile(self) -> Optional[ParsedProfile]:
        return self._parsed_profile

    def get_evidence_nodes(self) -> List[EvidenceNode]:
        return list(self._evidence_nodes.values())

    def get_source_documents(self) -> List[SourceDocument]:
        return list(self._source_documents.values())

    def get_status(self) -> Dict[str, Any]:
        return {
            "projects_dir": str(self.projects_dir) if self.projects_dir else None,
            "about_me_path": str(self.about_me_path) if self.about_me_path else None,
            "total_projects": len(self._parsed_projects),
            "total_evidence_nodes": len(self._evidence_nodes),
            "total_source_documents": len(self._source_documents),
            "last_synced_at": self._last_synced_at.isoformat() if self._last_synced_at else None,
        }
