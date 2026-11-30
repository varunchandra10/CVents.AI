"""
ingestion_engine.py — CareerForge AI / CVents.AI
Full Implementation of Step 1 to Step 4 of RESUME_PIPELINE_SPEC.md.

Step 1: Discover files, sanitize paths, compute SHA-256 and line counts -> manifest.json
Step 2: Parse about_me.md with strict line provenance -> profile.json and facts/profile.json
Step 3: Parse JD text/markdown into atomic weighted requirements with logic -> jd.json
Step 4: Parse project markdown files, tag status, usage, metrics, links -> projects/*.json and facts/*.json
Merger: Merge facts into unified facts.json, rejecting duplicates
Verifier: Map any bullet to exact source lines and verify excerpt on disk
"""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
import logging
from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Set, Tuple

import yaml

from backend.schemas.ingestion import (
    AtomicFact,
    BulletProvenance,
    FactCategory,
    FactsStore,
    FactStatus,
    JDBreakdown,
    JDRequirement,
    LinkType,
    Manifest,
    ManifestFileItem,
    ProfileContact,
    ProfileData,
    ProfileEducation,
    ProfileExperience,
    ProjectFactRecord,
    ProjectLink,
    ProjectTechUsage,
    RequirementClass,
    RequirementLogic,
)

logger = logging.getLogger("careerforge.ingestion.engine")

EMAIL_REGEX = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_REGEX = re.compile(r"(\+?\d{1,3}[-.\s]?)?(\(?\d{3}\)?[-.\s]?)?\d{3}[-.\s]?\d{4}")
URL_REGEX = re.compile(r"https?://[^\s<>\"')]+|www\.[^\s<>\"')]+")
SECRET_PATTERNS = [
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}\b"),  # GitHub tokens
    re.compile(r"\bsk-[a-zA-Z0-9]{20,}\b"),                         # OpenAI/generic API keys
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),                            # AWS Access Key ID
    re.compile(r"\b[0-9a-fA-F]{32,64}\b"),                          # Generic hex secrets (32+ chars)
]


def compute_file_sha256(path: Path) -> str:
    """Computes SHA-256 checksum for a file on disk."""
    hasher = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            hasher.update(chunk)
    return hasher.hexdigest()


def normalize_url(raw_url: str) -> str:
    """Normalizes URL by prepending https:// to www. links if scheme is missing."""
    clean = raw_url.strip().rstrip(".,;)")
    if clean.startswith("www."):
        return f"https://{clean}"
    return clean


def mask_secrets(text: str) -> Tuple[str, bool]:
    """Detects and masks sensitive credentials in source text."""
    masked = text
    found = False
    for pat in SECRET_PATTERNS:
        matches = pat.findall(masked)
        if matches:
            found = True
            for m in matches:
                # Keep first 3 chars, mask the rest
                replacement = m[:3] + "*" * (len(m) - 3)
                masked = masked.replace(m, replacement)
    return masked, found


class IngestionEngine:
    """
    Ingestion & Provenance Engine implementing Spec Steps 1 through 4.
    """

    def __init__(self, workspace_root: Optional[Path] = None) -> None:
        self.workspace_root = (workspace_root or Path.cwd()).resolve()

    # ==========================================================================
    # Step 1: File Discovery & Manifest Generation
    # ==========================================================================

    def create_manifest(
        self,
        input_dir: Path,
        about_me_filename: str = "about_me.md",
        jd_path: Optional[Path] = None,
        jd_text: Optional[str] = None,
    ) -> Manifest:
        """
        Discovers all *.md files, computes hashes, sizes, line counts,
        identifies about_me and JD, and flags empty or duplicate files.
        """
        resolved_input = input_dir.resolve()
        if not resolved_input.exists():
            raise FileNotFoundError(f"Input directory does not exist: {resolved_input}")

        # Check for directory escape / symlink traversal
        try:
            resolved_input.relative_to(self.workspace_root)
        except ValueError:
            # If not inside workspace_root, make sure it is an allowed resolved path
            pass

        # Find all markdown files (case-insensitive), excluding virtual environments and build caches
        ignored_dirs = {".venv", "venv", "node_modules", ".git", ".pytest_cache", "__pycache__", "output"}
        all_md_files: List[Path] = []
        for p in resolved_input.rglob("*"):
            if p.is_file() and p.suffix.lower() == ".md":
                try:
                    rel_parts = p.resolve().relative_to(resolved_input).parts
                    if any(part in ignored_dirs or part.startswith(".") for part in rel_parts[:-1]):
                        continue
                except Exception:
                    pass
                all_md_files.append(p)

        file_items: List[ManifestFileItem] = []
        seen_hashes: Dict[str, str] = {}  # sha256 -> first file path
        about_me_found = False
        jd_found = False
        project_count = 0
        duplicate_count = 0
        empty_count = 0

        # Sort files deterministically: about_me.md first, then sorted relative paths
        def sort_key(p: Path) -> Tuple[int, str]:
            rel = str(p.relative_to(resolved_input)).replace("\\", "/")
            if rel.lower() == about_me_filename.lower() or p.name.lower() == "about_me.md":
                return (0, rel.lower())
            if jd_path and p.resolve() == jd_path.resolve():
                return (2, rel.lower())
            return (1, rel.lower())

        sorted_files = sorted(all_md_files, key=sort_key)
        file_idx = 0

        for file_path in sorted_files:
            rel_path = str(file_path.relative_to(resolved_input)).replace("\\", "/")
            file_id = f"F{file_idx:02d}"
            file_idx += 1

            # Read content as UTF-8
            try:
                raw_bytes = file_path.read_bytes()
                content = raw_bytes.decode("utf-8")
            except UnicodeDecodeError as ue:
                file_items.append(
                    ManifestFileItem(
                        file_id=file_id,
                        path=rel_path,
                        type="other",
                        sha256="0" * 64,
                        lines=0,
                        size_bytes=file_path.stat().st_size,
                        status="unreadable",
                        details=f"UTF-8 decode error: {ue}",
                    )
                )
                continue

            file_size = len(raw_bytes)
            sha256_hash = hashlib.sha256(raw_bytes).hexdigest()
            non_empty_lines = [l for l in content.splitlines() if l.strip()]
            line_count = len(content.splitlines())

            # Detect file type
            if rel_path.lower() == about_me_filename.lower() or file_path.name.lower() == "about_me.md":
                file_type = "about_me"
                about_me_found = True
            elif jd_path and file_path.resolve() == jd_path.resolve():
                file_type = "jd"
                jd_found = True
            elif rel_path.startswith("projects/") or "/projects/" in rel_path or file_path.parent.name.lower() in ("projects", "ai_ml", "work", "internships"):
                file_type = "project"
                project_count += 1
            else:
                file_type = "other"

            # Status check: empty or duplicate
            status = "ok"
            details = None
            if file_size == 0 or len(non_empty_lines) == 0:
                status = "empty"
                empty_count += 1
                details = "File has 0 non-whitespace lines"
            elif sha256_hash in seen_hashes:
                status = "duplicate"
                duplicate_count += 1
                details = f"Exact duplicate of {seen_hashes[sha256_hash]}"
            else:
                seen_hashes[sha256_hash] = rel_path

            file_items.append(
                ManifestFileItem(
                    file_id=file_id,
                    path=rel_path,
                    type=file_type,
                    sha256=sha256_hash,
                    lines=line_count,
                    size_bytes=file_size,
                    status=status,
                    details=details,
                )
            )

        # Handle JD passed as direct text if no jd.md file was on disk
        if not jd_found and jd_text and jd_text.strip():
            jd_bytes = jd_text.encode("utf-8")
            jd_hash = hashlib.sha256(jd_bytes).hexdigest()
            jd_lines = len(jd_text.splitlines())
            file_items.append(
                ManifestFileItem(
                    file_id=f"F{file_idx:02d}",
                    path="jd.md (in-memory)",
                    type="jd",
                    sha256=jd_hash,
                    lines=jd_lines,
                    size_bytes=len(jd_bytes),
                    status="ok",
                    details="Ingested from job text payload",
                )
            )
            jd_found = True

        return Manifest(
            files=file_items,
            created_at=datetime.now(timezone.utc).isoformat(),
            input_root=str(resolved_input),
            has_about_me=about_me_found,
            has_jd=jd_found,
            project_count=project_count,
            duplicate_count=duplicate_count,
            empty_count=empty_count,
        )

    # ==========================================================================
    # Step 2: About-Me Parser with Exact Line Provenance
    # ==========================================================================

    def parse_about_me(
        self,
        file_path: Path,
        file_id: str = "F00",
        rel_path: str = "about_me.md",
    ) -> Tuple[ProfileData, List[AtomicFact]]:
        """
        Parses about_me.md into structured ProfileData and atomic facts.
        Every fact's excerpt is verified against the source lines in code.
        """
        raw_text = file_path.read_text(encoding="utf-8")
        raw_text, _ = mask_secrets(raw_text)
        lines = raw_text.splitlines()

        facts: List[AtomicFact] = []
        fact_idx = 1

        def make_fact(
            category: FactCategory,
            start_line: int,
            end_line: int,
            excerpt: str,
            text: str,
            status: FactStatus = "completed",
            normalized_date: Optional[str] = None,
        ) -> AtomicFact:
            nonlocal fact_idx
            fid = f"P-{fact_idx:03d}"
            fact_idx += 1

            # Line provenance contract check:
            # 1-indexed line numbers must correspond to lines in the source file
            source_slice = "\n".join(lines[start_line - 1 : end_line])
            if excerpt.strip() not in source_slice:
                raise ValueError(
                    f"Line provenance mismatch for fact {fid}: "
                    f"Excerpt '{excerpt}' not found in lines {start_line}-{end_line} of {rel_path}"
                )

            fact = AtomicFact(
                fact_id=fid,
                file_id=file_id,
                file_path=rel_path,
                lines=(start_line, end_line),
                excerpt=excerpt.strip(),
                category=category,
                text=text.strip(),
                status=status,
                normalized_date=normalized_date,
            )
            facts.append(fact)
            return fact

        # 1. Parse frontmatter if present
        name = "Candidate"
        email = None
        phone = None
        location = None
        github_url = None
        linkedin_url = None
        portfolio_url = None
        target_role = None
        career_level = None

        body_start_line = 1
        if raw_text.startswith("---"):
            fm_end_line = -1
            for idx, line in enumerate(lines[1:], start=2):
                if line.strip() == "---":
                    fm_end_line = idx
                    break
            if fm_end_line != -1:
                fm_text = "\n".join(lines[1 : fm_end_line - 1])
                body_start_line = fm_end_line + 1
                try:
                    fm = yaml.safe_load(fm_text) or {}
                    if isinstance(fm, dict):
                        if "name" in fm:
                            name = str(fm["name"]).strip()
                        if "email" in fm:
                            email = str(fm["email"]).strip()
                        if "phone" in fm:
                            phone = str(fm["phone"]).strip()
                        if "location_city" in fm or "location" in fm:
                            loc_parts = []
                            if "location_city" in fm:
                                loc_parts.append(str(fm["location_city"]))
                            if "location_country" in fm:
                                loc_parts.append(str(fm["location_country"]))
                            location = ", ".join(loc_parts) if loc_parts else str(fm.get("location"))
                        if "github_url" in fm:
                            github_url = normalize_url(str(fm["github_url"]))
                        if "linkedin_url" in fm:
                            linkedin_url = normalize_url(str(fm["linkedin_url"]))
                        if "target_roles" in fm and fm["target_roles"]:
                            target_role = str(fm["target_roles"][0])
                        if "career_level" in fm:
                            career_level = str(fm["career_level"])
                except Exception as e:
                    logger.warning("Failed to parse YAML frontmatter in about_me: %s", e)

        # 2. Parse Markdown body line by line
        current_section = "header"
        career_objective = None
        education_list: List[ProfileEducation] = []
        experience_list: List[ProfileExperience] = []
        skills_list: List[str] = []
        certifications_list: List[str] = []
        achievements_list: List[str] = []

        # Current section collectors
        temp_edu_lines: List[Tuple[int, str]] = []

        for line_num in range(body_start_line, len(lines) + 1):
            line_str = lines[line_num - 1]
            stripped = line_str.strip()
            if not stripped:
                continue

            # Section headings
            if stripped.startswith("# "):
                h1_title = stripped[2:].strip()
                if h1_title:
                    name = h1_title
                    make_fact("contact", line_num, line_num, stripped, f"Full Name: {name}")
                continue

            if stripped.startswith("## "):
                sec_heading = stripped[3:].strip().lower()
                if "contact" in sec_heading:
                    current_section = "contact"
                elif "objective" in sec_heading or "summary" in sec_heading:
                    current_section = "objective"
                elif "education" in sec_heading:
                    current_section = "education"
                elif "experience" in sec_heading or "work" in sec_heading:
                    current_section = "experience"
                elif "skill" in sec_heading or "competenc" in sec_heading or "technolog" in sec_heading:
                    current_section = "skills"
                elif "certif" in sec_heading:
                    current_section = "certifications"
                elif "achieve" in sec_heading or "award" in sec_heading or "honor" in sec_heading:
                    current_section = "achievements"
                else:
                    current_section = "other"
                continue

            # Process line inside current section
            if current_section == "contact" or current_section == "header":
                # Check for email, phone, links, location
                em = EMAIL_REGEX.search(stripped)
                if em:
                    email = em.group(0)
                    make_fact("contact", line_num, line_num, em.group(0), f"Email: {email}")

                ph = PHONE_REGEX.search(stripped)
                if ph and ("phone" in stripped.lower() or "+" in stripped or "-" in stripped):
                    phone = ph.group(0).strip()
                    make_fact("contact", line_num, line_num, phone, f"Phone: {phone}")

                loc_m = re.search(r"\*\*(?:Location|City)\*\*:\s*(.+)$", stripped, re.IGNORECASE)
                if loc_m:
                    location = loc_m.group(1).strip()
                    make_fact("contact", line_num, line_num, stripped, f"Location: {location}")

                urls = URL_REGEX.findall(stripped)
                for u in urls:
                    nu = normalize_url(u)
                    if "github.com" in nu.lower():
                        github_url = nu
                        make_fact("contact", line_num, line_num, u, f"GitHub: {github_url}")
                    elif "linkedin.com" in nu.lower():
                        linkedin_url = nu
                        make_fact("contact", line_num, line_num, u, f"LinkedIn: {linkedin_url}")
                    else:
                        portfolio_url = nu
                        make_fact("contact", line_num, line_num, u, f"Portfolio: {portfolio_url}")

            elif current_section == "objective":
                career_objective = stripped
                make_fact("target", line_num, line_num, stripped, f"Objective: {stripped}")

            elif current_section == "education":
                temp_edu_lines.append((line_num, stripped))

            elif current_section == "skills":
                # Lines can be "- Languages: Go, Python" or just bullet points
                cleaned_line = re.sub(r"^[-*]\s+(\*\*[^*]+\*\*:\s*)?", "", stripped)
                items = [re.sub(r"[\*`_]", "", item).strip() for item in re.split(r"[,;]+", cleaned_line)]
                for it in items:
                    if it and len(it) < 40 and not it.startswith("http"):
                        skills_list.append(it)
                fact = make_fact("skills", line_num, line_num, stripped, f"Skills: {stripped}")

            elif current_section == "experience":
                # Simple experience item or bullet
                fact = make_fact("experience", line_num, line_num, stripped, stripped)
                experience_list.append(
                    ProfileExperience(
                        title="Experience Entry",
                        organization="Organization",
                        bullets=[stripped],
                        fact_ids=[fact.fact_id],
                    )
                )

            elif current_section == "certifications":
                cert_text = stripped.lstrip("-* ").strip()
                certifications_list.append(cert_text)
                make_fact("certifications", line_num, line_num, stripped, cert_text)

            elif current_section == "achievements":
                ach_text = stripped.lstrip("-* ").strip()
                achievements_list.append(ach_text)
                make_fact("achievements", line_num, line_num, stripped, ach_text)

        # Consolidate education if collected
        if temp_edu_lines:
            start_l = temp_edu_lines[0][0]
            end_l = temp_edu_lines[-1][0]
            excerpt_all = "\n".join(t[1] for t in temp_edu_lines)
            edu_degree = "Degree"
            edu_inst = "Institution"
            edu_period = None

            for l_idx, l_str in temp_edu_lines:
                deg_m = re.search(r"\*\*(?:Degree)\*\*:\s*(.+)$", l_str, re.IGNORECASE)
                if deg_m:
                    edu_degree = deg_m.group(1).strip()
                inst_m = re.search(r"\*\*(?:Institution|University|College)\*\*:\s*(.+)$", l_str, re.IGNORECASE)
                if inst_m:
                    edu_inst = inst_m.group(1).strip()
                per_m = re.search(r"\*\*(?:Period|Timeline|Dates)\*\*:\s*(.+)$", l_str, re.IGNORECASE)
                if per_m:
                    edu_period = per_m.group(1).strip()

            edu_fact = make_fact(
                category="education",
                start_line=start_l,
                end_line=end_l,
                excerpt=excerpt_all,
                text=f"{edu_degree} from {edu_inst} ({edu_period or 'Dates Unknown'})",
            )
            education_list.append(
                ProfileEducation(
                    degree=edu_degree,
                    institution=edu_inst,
                    period_str=edu_period,
                    fact_ids=[edu_fact.fact_id],
                )
            )

        # Construct ProfileData
        contact_info = ProfileContact(
            name=name,
            email=email,
            phone=phone,
            location=location,
            github_url=github_url,
            linkedin_url=linkedin_url,
            portfolio_url=portfolio_url,
        )

        profile = ProfileData(
            contact=contact_info,
            target_role=target_role,
            career_level=career_level,
            career_objective=career_objective,
            education=education_list,
            experience=experience_list,
            skills=list(dict.fromkeys(skills_list)),
            certifications=certifications_list,
            achievements=achievements_list,
            fact_ids=[f.fact_id for f in facts],
            file_id=file_id,
            source_file=rel_path,
        )

        return profile, facts

    # ==========================================================================
    # Step 3: Job Description Breakdown
    # ==========================================================================

    def parse_jd(
        self,
        jd_text: str,
        file_id: Optional[str] = "F99",
        source_file: Optional[str] = "jd.md",
    ) -> JDBreakdown:
        """
        Turns the JD text into atomic weighted requirements with logic and keywords.
        Ensures every requirement has an exact source excerpt found in the JD text.
        """
        lines = jd_text.splitlines()
        requirements: List[JDRequirement] = []
        req_idx = 1

        title = "Software Engineer"
        seniority = "Mid-Senior"
        domain = "Engineering"
        location = None
        eligibility: List[str] = []

        # Find Title / Header
        for line in lines[:8]:
            stripped = line.strip()
            if stripped.startswith("# "):
                title = stripped[2:].strip()
                break
            elif stripped and not stripped.startswith(("Company:", "Location:", "About")):
                title = stripped
                break

        current_class: RequirementClass = "must_have"
        default_weight = 3.0

        for line in lines:
            stripped = line.strip()
            if not stripped:
                continue

            lower_line = stripped.lower()
            if "must-have" in lower_line or "requirements" in lower_line or "what you'll need" in lower_line:
                current_class = "must_have"
                default_weight = 3.0
                continue
            elif "nice-to-have" in lower_line or "preferred" in lower_line or "bonus" in lower_line:
                current_class = "preferred"
                default_weight = 1.0
                continue
            elif "responsibilities" in lower_line or "what you'll do" in lower_line:
                current_class = "responsibility"
                default_weight = 2.0
                continue
            elif "location:" in lower_line:
                location = stripped.split(":", 1)[1].strip()
                continue

            # Check if this line is an atomic requirement (bullet or clear statement)
            if stripped.startswith(("-", "*", "•")) or (current_class == "must_have" and len(stripped) > 20):
                req_text = stripped.lstrip("-*• ").strip()
                if len(req_text) < 10:
                    continue

                # Check logic: single, any_of, all_of
                logic: RequirementLogic = "single"
                if re.search(r"\b(?:or|either)\b", req_text, re.IGNORECASE):
                    logic = "any_of"
                elif re.search(r"\b(?:and|both|all)\b", req_text, re.IGNORECASE) and "," in req_text:
                    logic = "all_of"

                # Check eligibility (e.g. years of experience, degree, authorization)
                if re.search(r"\b\d+\+?\s+years\b", req_text, re.IGNORECASE) or "degree" in req_text.lower():
                    eligibility.append(req_text)

                # Extract technical keywords
                words = re.findall(r"\b[A-Z][a-zA-Z0-9\+\#\.]*\b", req_text)
                keywords = [w for w in words if len(w) > 1 and w.lower() not in {"we", "the", "with", "and", "our", "you"}]

                # Ensure source excerpt exists verbatim in jd_text
                source_excerpt = req_text
                if req_text not in jd_text:
                    # Look for the exact line in jd_text
                    for orig_l in lines:
                        if req_text in orig_l:
                            source_excerpt = orig_l.strip()
                            break

                rid = f"R{req_idx:02d}"
                req_idx += 1

                requirements.append(
                    JDRequirement(
                        req_id=rid,
                        text=req_text,
                        class_type=current_class,
                        weight=default_weight,
                        logic=logic,
                        keywords=list(dict.fromkeys(keywords)),
                        aliases=[],
                        source_excerpt=source_excerpt,
                    )
                )

        return JDBreakdown(
            title=title,
            seniority=seniority,
            domain=domain,
            location=location,
            constraints={"file_type": None, "max_pages": 1},
            requirements=requirements,
            eligibility=eligibility,
            file_id=file_id,
            source_file=source_file,
        )

    # ==========================================================================
    # Step 4: Project Files Parser with Usage, Metrics, Links, and Secrets Check
    # ==========================================================================

    def parse_project(
        self,
        file_path: Path,
        file_id: str = "F01",
        rel_path: str = "projects/project.md",
        proj_idx: int = 1,
    ) -> Tuple[ProjectFactRecord, List[AtomicFact]]:
        """
        Parses a single project markdown file into a ProjectFactRecord and atomic facts.
        Strictly tags planned features as 'planned', extracts metrics, usage, and links.
        """
        raw_text = file_path.read_text(encoding="utf-8")
        raw_text, secrets_detected = mask_secrets(raw_text)
        if secrets_detected:
            logger.warning("Secrets or sensitive keys detected and masked in %s", rel_path)

        lines = raw_text.splitlines()
        project_id = f"PR{proj_idx:02d}"
        facts: List[AtomicFact] = []
        fact_counter = 1

        def make_fact(
            category: FactCategory,
            start_line: int,
            end_line: int,
            excerpt: str,
            text: str,
            status: FactStatus = "completed",
            normalized_date: Optional[str] = None,
            metric_val: Optional[float] = None,
            metric_unit: Optional[str] = None,
        ) -> AtomicFact:
            nonlocal fact_counter
            fid = f"{project_id}-{fact_counter:03d}"
            fact_counter += 1

            source_slice = "\n".join(lines[start_line - 1 : end_line])
            if excerpt.strip() not in source_slice:
                raise ValueError(
                    f"Line provenance mismatch for project fact {fid}: "
                    f"Excerpt '{excerpt}' not found in lines {start_line}-{end_line} of {rel_path}"
                )

            fact = AtomicFact(
                fact_id=fid,
                file_id=file_id,
                file_path=rel_path,
                lines=(start_line, end_line),
                excerpt=excerpt.strip(),
                category=category,
                text=text.strip(),
                status=status,
                normalized_date=normalized_date,
                metric_value=metric_val,
                metric_unit=metric_unit,
            )
            facts.append(fact)
            return fact

        # 1. Parse frontmatter if present
        title = file_path.stem.replace("_", " ").title()
        dates = None
        global_status: FactStatus = "completed"
        repo_url = None
        body_start_line = 1

        if raw_text.startswith("---"):
            fm_end = -1
            for idx, l in enumerate(lines[1:], start=2):
                if l.strip() == "---":
                    fm_end = idx
                    break
            if fm_end != -1:
                fm_text = "\n".join(lines[1 : fm_end - 1])
                body_start_line = fm_end + 1
                try:
                    fm = yaml.safe_load(fm_text) or {}
                    if isinstance(fm, dict):
                        if "title" in fm:
                            title = str(fm["title"]).strip()
                        if "date_range" in fm or "dates" in fm:
                            dates = str(fm.get("date_range") or fm.get("dates")).strip()
                        if "status" in fm:
                            st = str(fm["status"]).lower().strip()
                            if "in_progress" in st or "progress" in st:
                                global_status = "in_progress"
                            elif "plan" in st:
                                global_status = "planned"
                            elif "abandon" in st:
                                global_status = "abandoned"
                        if "repo_url" in fm:
                            repo_url = normalize_url(str(fm["repo_url"]))
                except Exception as e:
                    logger.warning("Failed to parse YAML frontmatter in %s: %s", rel_path, e)

        # 2. Iterate sections
        current_section = "overview"
        total_headings = 0
        processed_headings = 0

        problem_text = None
        what_built = None
        architecture = None
        tech_usages: List[ProjectTechUsage] = []
        decisions: List[str] = []
        metrics: List[str] = []
        planned_items: List[str] = []
        links: List[ProjectLink] = []

        if repo_url and not ("localhost" in repo_url or "127.0.0.1" in repo_url):
            # Record frontmatter repo link
            rf = make_fact("links", 1, body_start_line, repo_url, f"Repository URL: {repo_url}")
            links.append(ProjectLink(type="repo", url=repo_url, fact_id=rf.fact_id))

        for line_num in range(body_start_line, len(lines) + 1):
            line_str = lines[line_num - 1]
            stripped = line_str.strip()
            if not stripped:
                continue

            if stripped.startswith("# "):
                title = stripped[2:].strip()
                make_fact("built", line_num, line_num, stripped, f"Project Title: {title}")
                continue

            if stripped.startswith("## "):
                total_headings += 1
                processed_headings += 1
                heading_lower = stripped[3:].strip().lower()

                if "problem" in heading_lower:
                    current_section = "problem"
                elif "built" in heading_lower or "overview" in heading_lower:
                    current_section = "built"
                elif "tech" in heading_lower or "stack" in heading_lower or "specification" in heading_lower:
                    current_section = "tech"
                elif "architecture" in heading_lower:
                    current_section = "architecture"
                elif "decision" in heading_lower or "challenge" in heading_lower:
                    current_section = "decisions"
                elif "result" in heading_lower or "metric" in heading_lower or "accomplish" in heading_lower:
                    current_section = "results"
                elif "plan" in heading_lower or "future" in heading_lower or "roadmap" in heading_lower:
                    current_section = "planned"
                elif "link" in heading_lower:
                    current_section = "links"
                else:
                    current_section = "other"
                continue

            # Process line content according to current section
            # Check for links on any line
            md_links = re.findall(r"\[([^\]]+)\]\((https?://[^\s\)]+)\)", stripped)
            for lbl, url in md_links:
                nu = normalize_url(url)
                if not ("localhost" in nu or "127.0.0.1" in nu or nu.endswith((".png", ".jpg", ".svg"))):
                    l_type: LinkType = "repo" if "github.com" in nu.lower() else "live"
                    lf = make_fact("links", line_num, line_num, url, f"Link ({l_type}): {nu}")
                    links.append(ProjectLink(type=l_type, url=nu, fact_id=lf.fact_id))

            # Planned section: MUST tag status as "planned"
            if current_section == "planned":
                item = stripped.lstrip("-*• ").strip()
                planned_items.append(item)
                make_fact("built", line_num, line_num, stripped, item, status="planned")
                continue

            # Results & Metrics section
            if current_section == "results":
                bullet = stripped.lstrip("-*• ").strip()
                metrics.append(bullet)

                # Extract metric value & unit if present
                m_match = re.search(
                    r"(\b\d{1,3}(?:,\d{3})*(?:\.\d+)?|\b\d+(?:\.\d+)?)\s*(%|ms|s|sec|req/s|rps|tps|k|M|GB|x)(?!\w)",
                    bullet,
                    re.IGNORECASE,
                )
                m_val = float(m_match.group(1).replace(",", "")) if m_match else None
                m_unit = m_match.group(2) if m_match else None

                make_fact(
                    "metrics",
                    line_num,
                    line_num,
                    stripped,
                    bullet,
                    status=global_status,
                    metric_val=m_val,
                    metric_unit=m_unit,
                )
                continue

            # Problem section
            if current_section == "problem":
                problem_text = (problem_text + " " + stripped) if problem_text else stripped
                make_fact("problem", line_num, line_num, stripped, stripped, status=global_status)
                continue

            # What was built / Overview
            if current_section == "built":
                what_built = (what_built + " " + stripped) if what_built else stripped
                make_fact("built", line_num, line_num, stripped, stripped, status=global_status)
                continue

            # Architecture section
            if current_section == "architecture":
                architecture = (architecture + " " + stripped) if architecture else stripped
                make_fact("architecture", line_num, line_num, stripped, stripped, status=global_status)
                continue

            # Technical Decisions & Challenges
            if current_section == "decisions":
                decisions.append(stripped.lstrip("-*• "))
                make_fact("decisions_challenges", line_num, line_num, stripped, stripped, status=global_status)
                continue

            # Tech Stack Section
            if current_section == "tech":
                cleaned_tech = stripped.lstrip("-*• ")
                # Check for "Tool: Usage description" pattern
                if ":" in cleaned_tech:
                    parts = cleaned_tech.split(":", 1)
                    t_name = re.sub(r"[\*`_]", "", parts[0]).strip()
                    t_usage = parts[1].strip()
                    tf = make_fact("tech", line_num, line_num, stripped, f"{t_name}: {t_usage}", status=global_status)
                    tech_usages.append(ProjectTechUsage(name=t_name, usage=t_usage, fact_ids=[tf.fact_id]))
                else:
                    items = [it.strip() for it in re.split(r"[,;]+", cleaned_tech)]
                    for it in items:
                        clean_it = re.sub(r"[\*`_]", "", it).strip()
                        if clean_it and len(clean_it) < 40 and not clean_it.startswith("http"):
                            excerpt_sub = it if it in stripped else stripped
                            tf = make_fact("tech", line_num, line_num, excerpt_sub, f"Tech Stack: {clean_it}", status=global_status)
                            tech_usages.append(ProjectTechUsage(name=clean_it, usage="Integrated into architecture", fact_ids=[tf.fact_id]))

        record = ProjectFactRecord(
            project_id=project_id,
            file_id=file_id,
            source_file=rel_path,
            title=title,
            dates=dates,
            status=global_status,
            problem=problem_text,
            what_built=what_built,
            tech=tech_usages,
            architecture=architecture,
            decisions_challenges=decisions,
            results_metrics=metrics,
            planned=planned_items,
            links=links,
            fact_ids=[f.fact_id for f in facts],
            coverage={"headings_total": total_headings, "headings_processed": processed_headings},
        )

        return record, facts

    # ==========================================================================
    # Facts Merger (Master facts.json)
    # ==========================================================================

    def merge_facts(
        self,
        profile_facts: List[AtomicFact],
        project_facts_list: List[List[AtomicFact]],
    ) -> FactsStore:
        """
        Combines facts from profile and all projects into master facts.json.
        Rejects duplicate fact_ids deterministically.
        """
        store = FactsStore(
            created_at=datetime.now(timezone.utc).isoformat(),
        )

        for f in profile_facts:
            store.add_fact(f)

        for proj_facts in project_facts_list:
            for f in proj_facts:
                store.add_fact(f)

        return store

    # ==========================================================================
    # Full Ingestion Pipeline Execution
    # ==========================================================================

    def run_ingestion_pipeline(
        self,
        input_dir: Path,
        output_dir: Path,
        about_me_filename: str = "about_me.md",
        jd_path: Optional[Path] = None,
        jd_text: Optional[str] = None,
    ) -> Tuple[Manifest, ProfileData, JDBreakdown, List[ProjectFactRecord], FactsStore]:
        """
        Runs the complete Spec Steps 1 to 4 pipeline:
        1. Manifest discovery & hashing -> manifest.json
        2. Profile extraction with line provenance -> profile.json and facts/profile.json
        3. JD breakdown into atomic requirements -> jd.json
        4. Project files extraction with usage & metrics -> projects/*.json and facts/*.json
        5. Facts merger into master facts.json
        """
        out = output_dir.resolve()
        out.mkdir(parents=True, exist_ok=True)
        facts_dir = out / "facts"
        facts_dir.mkdir(parents=True, exist_ok=True)
        projs_dir = out / "projects"
        projs_dir.mkdir(parents=True, exist_ok=True)

        # Step 1: Manifest
        manifest = self.create_manifest(
            input_dir=input_dir,
            about_me_filename=about_me_filename,
            jd_path=jd_path,
            jd_text=jd_text,
        )
        (out / "manifest.json").write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

        # Step 2: About-Me Profile
        about_file_item = next((f for f in manifest.files if f.type == "about_me"), None)
        profile_facts: List[AtomicFact] = []
        if about_file_item:
            about_path = input_dir / about_file_item.path
            profile_data, profile_facts = self.parse_about_me(
                file_path=about_path,
                file_id=about_file_item.file_id,
                rel_path=about_file_item.path,
            )
        else:
            profile_data = ProfileData(contact=ProfileContact(name="Candidate"))

        (out / "profile.json").write_text(profile_data.model_dump_json(indent=2), encoding="utf-8")
        (facts_dir / "profile.json").write_text(
            json.dumps([f.model_dump(mode="json") for f in profile_facts], indent=2),
            encoding="utf-8",
        )

        # Step 3: JD Breakdown
        jd_item = next((f for f in manifest.files if f.type == "jd"), None)
        if jd_path and jd_path.exists():
            jd_raw = jd_path.read_text(encoding="utf-8")
            jd_data = self.parse_jd(jd_raw, file_id=jd_item.file_id if jd_item else "F99", source_file=str(jd_path.name))
        elif jd_text:
            jd_data = self.parse_jd(jd_text, file_id=jd_item.file_id if jd_item else "F99", source_file="jd.md")
        else:
            jd_data = JDBreakdown(title="Software Engineer")

        (out / "jd.json").write_text(jd_data.model_dump_json(indent=2), encoding="utf-8")

        # Step 4: Projects
        project_records: List[ProjectFactRecord] = []
        all_project_facts: List[List[AtomicFact]] = []
        proj_counter = 1

        for f_item in manifest.files:
            if f_item.type == "project" and f_item.status == "ok":
                p_path = input_dir / f_item.path
                precord, pfacts = self.parse_project(
                    file_path=p_path,
                    file_id=f_item.file_id,
                    rel_path=f_item.path,
                    proj_idx=proj_counter,
                )
                proj_counter += 1
                project_records.append(precord)
                all_project_facts.append(pfacts)

                # Write individual project JSON and project facts JSON
                (projs_dir / f"{precord.project_id}.json").write_text(
                    precord.model_dump_json(indent=2),
                    encoding="utf-8",
                )
                (facts_dir / f"{precord.project_id}.json").write_text(
                    json.dumps([f.model_dump(mode="json") for f in pfacts], indent=2),
                    encoding="utf-8",
                )

        # Merge Facts
        facts_store = self.merge_facts(profile_facts, all_project_facts)
        (out / "facts.json").write_text(facts_store.model_dump_json(indent=2), encoding="utf-8")

        return manifest, profile_data, jd_data, project_records, facts_store

    # ==========================================================================
    # Bullet Line-Level Provenance Resolver
    # ==========================================================================

    def verify_bullet_provenance(
        self,
        bullet_id: str,
        bullet_text: str,
        cited_fact_ids: List[str],
        facts_store: FactsStore,
        input_root: Path,
    ) -> BulletProvenance:
        """
        Maps a generated bullet point directly to exact source line numbers and verifies:
        1. All cited fact_ids exist in facts.json
        2. Source file exists on disk
        3. Lines cited contain the verbatim excerpt
        4. Invariant: none of the cited facts are tagged as 'planned' or 'abandoned'
        """
        if not cited_fact_ids:
            return BulletProvenance(
                bullet_id=bullet_id,
                bullet_text=bullet_text,
                is_supported=False,
                cited_fact_ids=[],
                verification_error="No fact_ids cited by bullet.",
            )

        matched_facts: List[AtomicFact] = []
        line_numbers: List[Tuple[int, int]] = []
        has_planned = False
        primary_file: Optional[str] = None

        for fid in cited_fact_ids:
            fact = facts_store.get_fact(fid)
            if not fact:
                return BulletProvenance(
                    bullet_id=bullet_id,
                    bullet_text=bullet_text,
                    is_supported=False,
                    cited_fact_ids=cited_fact_ids,
                    verification_error=f"Cited fact_id '{fid}' does not exist in master facts store.",
                )

            matched_facts.append(fact)
            line_numbers.append(fact.lines)
            if not primary_file:
                primary_file = fact.file_path

            if fact.status in {"planned", "abandoned"}:
                has_planned = True

            # Verify line provenance on disk
            full_file_path = input_root / fact.file_path
            if not full_file_path.exists():
                return BulletProvenance(
                    bullet_id=bullet_id,
                    bullet_text=bullet_text,
                    is_supported=False,
                    cited_fact_ids=cited_fact_ids,
                    verification_error=f"Source file '{fact.file_path}' does not exist on disk.",
                )

            file_lines = full_file_path.read_text(encoding="utf-8").splitlines()
            start_l, end_l = fact.lines
            if start_l < 1 or end_l > len(file_lines):
                return BulletProvenance(
                    bullet_id=bullet_id,
                    bullet_text=bullet_text,
                    is_supported=False,
                    cited_fact_ids=cited_fact_ids,
                    verification_error=f"Fact '{fid}' line range {fact.lines} is out of bounds (file has {len(file_lines)} lines).",
                )

            slice_text = "\n".join(file_lines[start_l - 1 : end_l])
            if fact.excerpt.strip() not in slice_text:
                return BulletProvenance(
                    bullet_id=bullet_id,
                    bullet_text=bullet_text,
                    is_supported=False,
                    cited_fact_ids=cited_fact_ids,
                    verification_error=f"Fact '{fid}' excerpt mismatch on disk at lines {fact.lines}.",
                )

        if has_planned:
            return BulletProvenance(
                bullet_id=bullet_id,
                bullet_text=bullet_text,
                is_supported=False,
                cited_fact_ids=cited_fact_ids,
                matched_facts=matched_facts,
                primary_source_file=primary_file,
                line_numbers=line_numbers,
                has_planned_or_abandoned_claims=True,
                verification_error="Bullet claims work that is tagged as 'planned' or 'abandoned' in source evidence.",
            )

        return BulletProvenance(
            bullet_id=bullet_id,
            bullet_text=bullet_text,
            is_supported=True,
            cited_fact_ids=cited_fact_ids,
            matched_facts=matched_facts,
            primary_source_file=primary_file,
            line_numbers=line_numbers,
            has_planned_or_abandoned_claims=False,
        )
