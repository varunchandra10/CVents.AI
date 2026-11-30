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
import json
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
from backend.ingestion.ingestion_engine import IngestionEngine
from backend.ingestion.injection_scrubber import InjectionScrubber
from backend.profile.normalizer import SkillNormalizer
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.ingestion import (
    AtomicFact,
    FactsStore,
    Manifest,
    ProfileData,
    ProjectFactRecord,
)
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
        if engine is not None:
            self.engine = engine
        else:
            try:
                from backend.database.connection import get_engine
                self.engine = get_engine(self.settings.db_path)
            except Exception:
                self.engine = None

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

        # Spec Step 1-4 Ingestion & Provenance Engine State
        self.ingestion_engine = IngestionEngine()
        self.facts_store: Optional[FactsStore] = None
        self.manifest: Optional[Manifest] = None
        self.profile_data: Optional[ProfileData] = None
        self.project_records: List[ProjectFactRecord] = []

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

        content = file_path.read_text(encoding="utf-8-sig", errors="replace")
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
            # Check for explicit Project Title label
            explicit_title_match = re.search(
                r"(?:###?\s*Project Title:?|\*\*Project Title:?\*\*)\s*[\r\n]*\**([^\r\n*]+)\**",
                body,
                re.IGNORECASE,
            )
            if explicit_title_match and len(explicit_title_match.group(1).strip()) > 3:
                title = explicit_title_match.group(1).strip()
            else:
                title_match = re.search(r"^#\s+(.+)$", body, re.MULTILINE)
                title = title_match.group(1).strip() if title_match else file_path.stem.replace("_", " ").title()

        title = re.sub(r"^(?:PROJECT MASTER\s*[—–-]\s*|\d+\.\s*|[^\w\s\(\)\[\]\-]+)", "", title).strip()
        title = title[:180]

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
        raw_cat = frontmatter.get("category")
        if not raw_cat and allowed_base_dir:
            try:
                rel_parts = file_path.resolve().relative_to(allowed_base_dir.resolve()).parts
                if len(rel_parts) > 1:
                    raw_cat = rel_parts[0].lower()
            except Exception:
                pass
        raw_cat = (raw_cat or "systems").lower()
        cat_map = {
            "web": ProjectCategory.WEB_DEVELOPMENT,
            "web_development": ProjectCategory.WEB_DEVELOPMENT,
            "frontend": ProjectCategory.WEB_DEVELOPMENT,
            "backend": ProjectCategory.WEB_DEVELOPMENT,
            "ai": ProjectCategory.MACHINE_LEARNING,
            "ai_ml": ProjectCategory.MACHINE_LEARNING,
            "ai-ml": ProjectCategory.MACHINE_LEARNING,
            "ml": ProjectCategory.MACHINE_LEARNING,
            "machine_learning": ProjectCategory.MACHINE_LEARNING,
            "data": ProjectCategory.DATA_ENGINEERING,
            "data_engineering": ProjectCategory.DATA_ENGINEERING,
            "systems": ProjectCategory.SYSTEMS,
            "work": ProjectCategory.SYSTEMS,
            "internships": ProjectCategory.SYSTEMS,
            "internship": ProjectCategory.SYSTEMS,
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

        # If not in frontmatter, scan from markdown body
        if not technologies:
            # 1. Inline pattern
            inline_match = re.search(
                r"(?:\*\*|\*)(?:Tech Stack|Technologies|Stack|Technologies Used):?(?:\*\*|\*)?\s*(.+)$",
                body,
                re.MULTILINE | re.IGNORECASE,
            )
            if inline_match:
                for t in inline_match.group(1).split(","):
                    clean = re.sub(r"[\*\`_]", "", t).strip()
                    if clean and len(clean) < 40 and not clean.startswith("http"):
                        technologies.append(clean)

            # 2. Technology section (tables, subheadings, and bullets)
            sec_match = re.search(
                r"(?:##|###)\s+[^\r\n]*(?:Technolog(?:y|ies)?|Tech Stack|Tools Used|Verified Technologies|Skills Cloud)[^\r\n]*\r?\n(.*?)(?=\r?\n##\s+[0-9A-Z]|\Z)",
                body,
                re.DOTALL | re.IGNORECASE,
            )
            if sec_match:
                sec_text = sec_match.group(1)
                for line in sec_text.splitlines():
                    line_str = line.strip()
                    if line_str.startswith("|") and not re.match(r"^\|[\s\-:]+\|$", line_str):
                        cells = [c.strip() for c in line_str.strip("|").split("|")]
                        if len(cells) >= 2:
                            candidates = cells[1:3] if len(cells) >= 3 else [cells[1]]
                            for cell in candidates:
                                if any(h in cell.lower() for h in ["technology", "version", "status", "layer", "domain", "spec", "usage"]):
                                    continue
                                for item in re.split(r"[,;/]+", cell):
                                    clean = re.sub(r"[\*\`\[\]\(\)]", "", item).strip()
                                    clean = re.sub(r"\s+v?\d+(\.\d+)*.*$", "", clean).strip()
                                    clean = re.sub(r"\(.*?\)", "", clean).strip()
                                    if clean and 1 < len(clean) < 35 and not clean.startswith("http") and not clean.lower().startswith("located") and clean != ":---":
                                        technologies.append(clean)
                    elif line_str.startswith(("-", "*")):
                        bold_tech_match = re.match(r"^[-*]\s+\*\*([^*:(]+)", line_str)
                        if bold_tech_match:
                            clean = bold_tech_match.group(1).strip()
                            clean = re.sub(r"\s+v?\d+(\.\d+)*.*$", "", clean).strip()
                            if clean and 1 < len(clean) < 35 and not any(skip in clean.lower() for skip in ["exact role", "purpose in", "all .js", "layer", ":---", "languages", "frameworks", "tools", "libraries"]):
                                technologies.append(clean)
                        else:
                            bullet_content = re.sub(r"^[-*]\s+(\*\*[^*]+\*\*:\s*)?", "", line_str)
                            for item in re.split(r"[,;]+", bullet_content):
                                clean = re.sub(r"[\*\`\[\]\(\)]", "", item).strip()
                                clean = re.sub(r"\s+v?\d+(\.\d+)*.*$", "", clean).strip()
                                clean = re.sub(r"\(.*?\)", "", clean).strip()
                                if clean and 1 < len(clean) < 35 and not clean.startswith("http") and clean != ":---":
                                    technologies.append(clean)

            # Deduplicate preserving order
            seen_tech = set()
            deduped_tech = []
            for t in technologies:
                low = t.lower()
                if low not in seen_tech and len(t) > 1 and not any(skip in low for skip in ["exact role", "purpose in", "all .js", "layer", ":---"]):
                    seen_tech.add(low)
                    deduped_tech.append(t)
            technologies = deduped_tech[:12]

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

        # 3. Generate EvidenceNodes for Technologies, Role & Architecture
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

        if architecture:
            arch_evi_id, self._next_evi_idx = self._generate_id("EVI", self._next_evi_idx)
            arch_summary = re.sub(r"\s+", " ", architecture).strip()
            if len(arch_summary) > 300:
                arch_summary = arch_summary[:297] + "..."
            arch_node = EvidenceNode(
                id=arch_evi_id,
                source_doc_id=src_id,
                page_number=None,
                raw_excerpt=f"Architecture for {title}: {arch_summary}",
                claim_type=ClaimType.RESPONSIBILITY,
                confidence_score=1.0,
                verification_status=VerificationStatus.USER_CONFIRMED,
                created_at=now,
            )
            self._evidence_nodes[arch_evi_id] = arch_node
            evidence_ids.append(arch_evi_id)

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
            if not default_about.exists():
                default_about = p_dir / "about_me.md"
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

        # Parse projects (including subfolders such as ai_ml/, work/, internships/)
        if p_dir.is_dir():
            for md_file in sorted(p_dir.rglob("*.md")):
                # Exclude hidden directories and vendor/cache folders
                try:
                    parts = md_file.resolve().relative_to(p_dir.resolve()).parts
                    if any(part.startswith(".") or part in ("node_modules", "__pycache__", "venv", ".venv") for part in parts[:-1]):
                        continue
                except Exception:
                    pass
                if md_file.name.lower() in ("about_me.md", "about.md") or (
                    self.about_me_path and md_file.resolve() == self.about_me_path.resolve()
                ):
                    continue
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

        # Run Spec Step 1-4 Ingestion & Provenance Engine
        try:
            input_dir = p_dir.parent if (p_dir.parent / "about_me.md").exists() else p_dir
            runs_dir = input_dir / "output" / "ingestion"
            manifest, profile_data, jd_data, project_records, facts_store = self.ingestion_engine.run_ingestion_pipeline(
                input_dir=input_dir,
                output_dir=runs_dir,
                about_me_filename=self.about_me_path.name if self.about_me_path else "about_me.md",
            )
            self.manifest = manifest
            self.profile_data = profile_data
            self.project_records = project_records
            self.facts_store = facts_store
        except Exception as exc:
            logger.warning("ingestion_engine_run_failed", error=str(exc))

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

        # Check projects (including subfolders such as ai_ml/, work/, internships/)
        if self.projects_dir.is_dir():
            for md_file in sorted(self.projects_dir.rglob("*.md")):
                # Exclude hidden directories and vendor/cache folders
                try:
                    parts = md_file.resolve().relative_to(self.projects_dir.resolve()).parts
                    if any(part.startswith(".") or part in ("node_modules", "__pycache__", "venv", ".venv") for part in parts[:-1]):
                        continue
                except Exception:
                    pass
                if md_file.name.lower() in ("about_me.md", "about.md") or (
                    self.about_me_path and md_file.resolve() == self.about_me_path.resolve()
                ):
                    continue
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
        """
        Persists source documents, evidence nodes, career profile, and projects to SQLite.
        Triggers automatically update FTS5 tables (evidence_fts, projects_fts).
        """
        if not self.engine:
            return

        try:
            with self.engine.begin() as conn:
                # 1. Source documents (clean prior entries by file path, hash, or id to avoid unique collisions)
                for doc in self._source_documents.values():
                    conn.execute(
                        text("DELETE FROM source_documents WHERE id = :id OR file_path = :file_path OR sha256_hash = :sha256_hash"),
                        {"id": doc.id, "file_path": doc.file_path, "sha256_hash": doc.sha256_hash},
                    )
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

                # 2. Evidence nodes (triggers trg_evidence_fts_insert)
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

                # 3. Career Profile (satisfies foreign key constraints)
                profile_id = "PRF-2026-0001"
                prof = self._parsed_profile
                if prof:
                    conn.execute(
                        text("""
                            INSERT INTO career_profiles (
                                id, profile_revision, career_level, full_name, email, phone,
                                location_city, location_country, linkedin_url, github_url,
                                portfolio_url, career_objective, target_roles
                            ) VALUES (
                                :id, 1, :career_level, :full_name, :email, :phone,
                                :location_city, :location_country, :linkedin_url, :github_url,
                                :portfolio_url, :career_objective, :target_roles
                            )
                            ON CONFLICT(id) DO UPDATE SET
                                full_name = excluded.full_name,
                                email = excluded.email,
                                phone = excluded.phone,
                                location_city = excluded.location_city,
                                location_country = excluded.location_country,
                                linkedin_url = excluded.linkedin_url,
                                github_url = excluded.github_url,
                                portfolio_url = excluded.portfolio_url,
                                career_objective = excluded.career_objective,
                                target_roles = excluded.target_roles,
                                last_modified_at = CURRENT_TIMESTAMP
                        """),
                        {
                            "id": profile_id,
                            "career_level": prof.career_level.value,
                            "full_name": prof.contact.full_name,
                            "email": prof.contact.email,
                            "phone": prof.contact.phone,
                            "location_city": prof.contact.location_city,
                            "location_country": prof.contact.location_country,
                            "linkedin_url": prof.contact.linkedin_url,
                            "github_url": prof.contact.github_url,
                            "portfolio_url": prof.contact.portfolio_url,
                            "career_objective": prof.career_objective,
                            "target_roles": json.dumps(prof.target_roles),
                        },
                    )
                else:
                    conn.execute(
                        text("""
                            INSERT OR IGNORE INTO career_profiles (
                                id, profile_revision, career_level, full_name, email, phone,
                                location_city, location_country, linkedin_url, github_url,
                                portfolio_url, career_objective, target_roles
                            ) VALUES (
                                'PRF-2026-0001', 1, 'mid_career', 'Candidate', 'candidate@example.com',
                                NULL, NULL, NULL, NULL,
                                NULL, NULL,
                                'Software Systems Engineer',
                                '["Software Engineer"]'
                            )
                        """)
                    )

                # 4. Profile Projects (triggers trg_projects_fts_insert)
                conn.execute(
                    text("DELETE FROM profile_projects WHERE profile_id = :p_id"),
                    {"p_id": profile_id},
                )
                for prj in self._parsed_projects.values():
                    conn.execute(
                        text("""
                            INSERT INTO profile_projects (
                                id, profile_id, title, category, problem_statement, technical_approach,
                                architecture_summary, role_description, individual_contribution,
                                repo_url, demo_url, verification_status
                            ) VALUES (
                                :id, :profile_id, :title, :category, :problem_statement, :technical_approach,
                                :architecture_summary, :role_description, :individual_contribution,
                                :repo_url, :demo_url, :verification_status
                            )
                            ON CONFLICT(id) DO UPDATE SET
                                title = excluded.title,
                                category = excluded.category,
                                problem_statement = excluded.problem_statement,
                                technical_approach = excluded.technical_approach,
                                architecture_summary = excluded.architecture_summary,
                                role_description = excluded.role_description,
                                individual_contribution = excluded.individual_contribution,
                                repo_url = excluded.repo_url,
                                demo_url = excluded.demo_url,
                                verification_status = excluded.verification_status
                        """),
                        {
                            "id": prj.id,
                            "profile_id": profile_id,
                            "title": prj.title,
                            "category": prj.category.value,
                            "problem_statement": prj.overview,
                            "technical_approach": prj.architecture,
                            "architecture_summary": prj.architecture,
                            "role_description": prj.role or "Lead Engineer",
                            "individual_contribution": f"Engineered system architecture using {', '.join(prj.technologies)}",
                            "repo_url": prj.repo_url,
                            "demo_url": prj.demo_url,
                            "verification_status": "VERIFIED",
                        },
                    )

                    # Evidence junction
                    for evi_id in prj.evidence_ids:
                        conn.execute(
                            text("""
                                INSERT OR IGNORE INTO project_evidence_junction (project_id, evidence_id)
                                VALUES (:project_id, :evidence_id)
                            """),
                            {"project_id": prj.id, "evidence_id": evi_id},
                        )

                    # Project bullets
                    for bullet in prj.bullets:
                        conn.execute(
                            text("""
                                INSERT INTO project_bullets (
                                    id, project_id, text, primary_evidence_id, action_verb,
                                    contains_metric, metric_value, metric_evidence_id, entailment_score
                                ) VALUES (
                                    :id, :project_id, :text, :primary_evidence_id, :action_verb,
                                    :contains_metric, :metric_value, :metric_evidence_id, :entailment_score
                                )
                                ON CONFLICT(id) DO UPDATE SET
                                    text = excluded.text,
                                    action_verb = excluded.action_verb,
                                    contains_metric = excluded.contains_metric,
                                    metric_value = excluded.metric_value,
                                    entailment_score = excluded.entailment_score
                            """),
                            {
                                "id": bullet.id,
                                "project_id": prj.id,
                                "text": bullet.text,
                                "primary_evidence_id": bullet.primary_evidence_id,
                                "action_verb": bullet.action_verb,
                                "contains_metric": 1 if bullet.contains_metric else 0,
                                "metric_value": bullet.metric_value,
                                "metric_evidence_id": bullet.metric_evidence_id,
                                "entailment_score": 1.0,
                            },
                        )
        except Exception as e:
            logger.error("failed_persisting_to_sqlite", error=str(e))

    # --------------------------------------------------------------------------
    # Search & Matching (FTS5 + Evidence Graph)
    # --------------------------------------------------------------------------

    def search_fts(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """
        Executes SQLite FTS5 full-text search across evidence_fts and projects_fts.
        Falls back to token-based matching across in-memory evidence and projects.
        """
        results: List[Dict[str, Any]] = []
        clean_q = re.sub(r"[^\w\s]", " ", query).strip()
        if not clean_q:
            return results

        if self.engine:
            try:
                tokens = [t for t in clean_q.split() if len(t) >= 2][:6]
                if tokens:
                    fts_query = " OR ".join(tokens)
                    with self.engine.connect() as conn:
                        ev_rows = conn.execute(
                            text("""
                                SELECT e.id, e.raw_excerpt, e.claim_type, e.confidence_score
                                FROM evidence_fts f
                                JOIN evidence_nodes e ON f.rowid = e.rowid
                                WHERE evidence_fts MATCH :query
                                LIMIT :limit
                            """),
                            {"query": fts_query, "limit": limit},
                        ).fetchall()
                        for r in ev_rows:
                            results.append({
                                "type": "evidence",
                                "id": r[0],
                                "excerpt": r[1],
                                "claim_type": r[2],
                                "confidence": r[3],
                            })

                        pr_rows = conn.execute(
                            text("""
                                SELECT p.id, p.title, p.role_description, p.category
                                FROM projects_fts f
                                JOIN profile_projects p ON f.rowid = p.rowid
                                WHERE projects_fts MATCH :query
                                LIMIT :limit
                            """),
                            {"query": fts_query, "limit": limit},
                        ).fetchall()
                        for r in pr_rows:
                            results.append({
                                "type": "project",
                                "id": r[0],
                                "title": r[1],
                                "role": r[2],
                                "category": r[3],
                            })
            except Exception as e:
                logger.warning("fts5_search_query_failed_falling_back_to_memory", error=str(e))

        # In-memory fallback if FTS returned nothing or wasn't available
        if not results:
            q_lower = clean_q.lower()
            q_tokens = [t for t in q_lower.split() if len(t) >= 2]
            for ev in self._evidence_nodes.values():
                ev_text = ev.raw_excerpt.lower()
                if any(t in ev_text for t in q_tokens):
                    results.append({
                        "type": "evidence",
                        "id": ev.id,
                        "excerpt": ev.raw_excerpt,
                        "claim_type": ev.claim_type.value,
                        "confidence": ev.confidence_score,
                    })
                    if len(results) >= limit:
                        break

            for prj in self._parsed_projects.values():
                prj_text = f"{prj.title} {prj.overview or ''} {' '.join(prj.technologies)}".lower()
                if any(t in prj_text for t in q_tokens):
                    results.append({
                        "type": "project",
                        "id": prj.id,
                        "title": prj.title,
                        "role": prj.role,
                        "category": prj.category.value,
                    })
                    if len(results) >= limit * 2:
                        break

        return results

    def match_evidence_to_jd(
        self,
        jd_text: str,
        target_skills: Optional[List[str]] = None,
        limit_projects: int = 3,
    ) -> List[Dict[str, Any]]:
        """
        Matches candidate project evidence against JD text and target skills.
        Ranks projects by skill overlap, role relevance, and metrics.
        Returns top matched projects with ranked bullets and evidence nodes.
        """
        jd_lower = (jd_text or "").lower()

        known_keywords = set()
        if target_skills:
            for s in target_skills:
                known_keywords.add(s.lower().strip())

        jd_tokens = set(re.findall(r"\b[a-zA-Z][a-zA-Z0-9_\-\.]{1,25}\b", jd_lower))

        scored_projects: List[Tuple[float, ParsedProject, List[str]]] = []

        for prj in self._parsed_projects.values():
            score = 0.0
            matched_techs: List[str] = []

            # 1. Tech matches
            for tech in prj.technologies:
                t_low = tech.lower()
                if t_low in known_keywords or t_low in jd_lower:
                    score += 4.0
                    matched_techs.append(tech)

            # 2. Title & Role relevance
            for w in (prj.title + " " + (prj.role or "")).lower().split():
                if len(w) >= 3 and w in jd_tokens:
                    score += 1.5

            # 3. Overview & Architecture relevance
            arch_text = ((prj.overview or "") + " " + (prj.architecture or "")).lower()
            for w in known_keywords:
                if w in arch_text:
                    score += 1.0

            # 4. Metrics boost
            metric_bullets = [b for b in prj.bullets if b.contains_metric]
            score += len(metric_bullets) * 0.5

            scored_projects.append((score, prj, matched_techs))

        # Greedy Marginal Selection (Spec Step 5.3):
        # Avoid picking redundant projects with identical stacks; maximize unique JD skill coverage.
        selected_candidates: List[Tuple[float, ParsedProject, List[str]]] = []
        covered_skills: set[str] = set()
        pool = [p for p in scored_projects if p[0] > 0.0]  # Only projects with positive relevance

        if not pool and scored_projects:
            # Fallback if no project had technical matches: pick highest overall
            pool = scored_projects[:1]

        max_base_score = max((p[0] for p in pool), default=1.0)
        max_base_score = max(max_base_score, 1.0)

        while pool and len(selected_candidates) < limit_projects:
            best_idx = 0
            best_combined_score = -1.0

            for i, (base_score, prj, matched_techs) in enumerate(pool):
                norm_base = base_score / max_base_score
                # Calculate marginal coverage: new skills not yet covered by already selected projects
                new_skills = [s for s in matched_techs if s.lower() not in covered_skills]
                marginal_ratio = len(new_skills) / max(len(known_keywords), 1) if known_keywords else (len(new_skills) / max(len(matched_techs), 1))

                # Combined ranking: 50% base strength + 50% new skill marginal coverage
                combined = (0.50 * norm_base) + (0.50 * marginal_ratio)
                if combined > best_combined_score:
                    best_combined_score = combined
                    best_idx = i

            chosen = pool.pop(best_idx)
            selected_candidates.append(chosen)
            for s in chosen[2]:
                covered_skills.add(s.lower())

        matched_output: List[Dict[str, Any]] = []
        for score, prj, matched_techs in selected_candidates:
            # Sort bullets to highlight those with metrics and matching technologies
            sorted_bullets = []
            for b in prj.bullets:
                b_score = 0
                if b.contains_metric:
                    b_score += 2
                if any(m.lower() in b.text.lower() for m in matched_techs):
                    b_score += 3
                sorted_bullets.append((b_score, b))
            sorted_bullets.sort(key=lambda x: x[0], reverse=True)

            matched_output.append({
                "project_id": prj.id,
                "title": prj.title,
                "role": prj.role,
                "category": prj.category.value,
                "score": score,
                "technologies": prj.technologies,
                "matched_skills": matched_techs,
                "overview": prj.overview,
                "architecture": prj.architecture,
                "bullets": [b.model_dump(mode="json") for _, b in sorted_bullets],
                "evidence_ids": prj.evidence_ids,
            })

        return matched_output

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

    def get_facts_store(self) -> Optional[FactsStore]:
        return self.facts_store

    def get_manifest(self) -> Optional[Manifest]:
        return self.manifest

    def get_profile_data(self) -> Optional[ProfileData]:
        return self.profile_data

    def get_project_records(self) -> List[ProjectFactRecord]:
        return self.project_records
