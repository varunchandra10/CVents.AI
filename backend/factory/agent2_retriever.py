"""
agent2_retriever.py — CVents.AI Factory Agent-2 (MD Vault Retriever)
Reads about_me.md and projects/*.md via MarkdownProjectStore, ranks relevant
projects and bullets against IngestedJD with line/file provenance, and flags
missing JD skills without ever fabricating experience.
"""

from __future__ import annotations

from pathlib import Path
import re
from typing import Any, Dict, List, Optional, Set

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.factory.contracts import (
    AgentResult,
    FactorySession,
    FactoryState,
    IngestedJD,
    RetrievedContext,
    RetrievedProject,
)
from backend.generation.ats_gap_checker import TECH_ALIASES
from backend.ingestion.markdown_store import MarkdownProjectStore, ParsedProfile, ParsedProject

logger = get_logger("cvents.factory.agent2_retriever")


def _skill_variants(skill: str) -> Set[str]:
    """Expands a skill or 'Full Name (ACRONYM)' into searchable lowercase variants."""
    raw = skill.strip().lower()
    variants: Set[str] = {raw}
    m = re.match(r"^(.+?)\s*\(([^)]+)\)$", raw)
    if m:
        full_part = m.group(1).strip()
        acro_part = m.group(2).strip()
        variants.add(full_part)
        variants.add(acro_part)
    for base in list(variants):
        if base in TECH_ALIASES:
            variants.update(TECH_ALIASES[base])
    return {v for v in variants if v}


def _skill_in_text(skill: str, text_lower: str) -> bool:
    for v in _skill_variants(skill):
        if re.search(rf"(?<!\w){re.escape(v)}(?!\w)", text_lower):
            return True
    return False


class Agent2Retriever:
    """
    Agent-2: Markdown Vault Retriever.
    Extracts verified candidate profile, education, projects, and skills from
    about_me.md and projects/*.md, ranked for the target IngestedJD.
    """

    def __init__(self, store: Optional[MarkdownProjectStore] = None) -> None:
        self.store = store or MarkdownProjectStore()

    def retrieve(self, session: FactorySession) -> AgentResult[FactorySession]:
        """
        Retrieves and ranks vault evidence for session.ingested_jd.
        Transitions session from RETRIEVING -> BUILDING_DOCX on success.
        """
        if session.state != FactoryState.RETRIEVING or not session.ingested_jd:
            return AgentResult.failure(
                error_code="INVALID_STATE",
                user_message="Session is not in RETRIEVING state or lacks IngestedJD.",
                recoverable=False,
            )

        jd: IngestedJD = session.ingested_jd
        profile: Optional[ParsedProfile] = self.store.get_profile()
        projects: List[ParsedProject] = self.store.get_projects()

        if (profile is None or not projects) and hasattr(self.store, "load_all"):
            try:
                settings = get_settings()
                p_dir = Path(settings.projects_dir)
                about_path = Path(settings.about_me_path)
                if p_dir.is_dir() or about_path.is_file():
                    self.store.load_all(
                        projects_dir=p_dir,
                        about_me_path=about_path if about_path.is_file() else None,
                    )
                    profile = self.store.get_profile()
                    projects = self.store.get_projects()
            except Exception as exc:
                logger.warning("agent2_auto_load_failed", error=str(exc))

        if profile is None or not projects:
            msg = (
                "Your Markdown vault is empty or missing about_me.md / projects/*.md. "
                "Add your profile and project markdown files, then sync the vault."
            )
            session.error_code = "VAULT_EMPTY"
            session.error_message = msg
            session.transition_to(FactoryState.FAILED)
            return AgentResult.failure(
                error_code="VAULT_EMPTY",
                user_message=msg,
                recoverable=True,
            )

        # Build searchable vault corpus for skill presence checks
        profile_skills = list(profile.skills or [])
        all_project_techs: List[str] = []
        for p in projects:
            all_project_techs.extend(p.technologies or [])
        all_vault_skills = list(dict.fromkeys(profile_skills + all_project_techs))

        # Score and rank each project against JD must-have, nice-to-have, and ATS phrases
        ranked: List[RetrievedProject] = []
        for p in projects:
            bullet_texts = [b.text for b in (p.bullets or []) if getattr(b, "text", "").strip()]
            corpus = " ".join(
                [
                    p.title or "",
                    p.role or "",
                    p.overview or "",
                    " ".join(p.technologies or []),
                    " ".join(bullet_texts),
                ]
            ).lower()

            score = 0.0
            for sk in jd.must_have_skills:
                if _skill_in_text(sk, corpus):
                    score += 3.0
            for sk in jd.nice_to_have_skills:
                if _skill_in_text(sk, corpus):
                    score += 1.5
            for phrase in jd.ats_keyword_phrases:
                if phrase.strip().lower() in corpus:
                    score += 1.0
            # Slight tie-breaker for projects with richer verified metrics
            if bullet_texts:
                score += min(len(bullet_texts) * 0.1, 0.5)

            ranked.append(
                RetrievedProject(
                    id=p.id,
                    title=p.title,
                    role=p.role,
                    date_range=p.date_range,
                    technologies=list(p.technologies or []),
                    bullets=bullet_texts,
                    provenance_file=p.source_file,
                    relevance_score=round(score, 2),
                )
            )

        ranked.sort(key=lambda item: item.relevance_score, reverse=True)

        # Determine which JD skills exist in the vault vs. missing
        full_vault_corpus = " ".join(
            [
                " ".join(all_vault_skills),
                " ".join(rp.title + " " + " ".join(rp.bullets) for rp in ranked),
            ]
        ).lower()

        matched_skills: List[str] = []
        missing_from_vault: List[str] = []
        for sk in jd.must_have_skills:
            if _skill_in_text(sk, full_vault_corpus):
                matched_skills.append(sk)
            else:
                missing_from_vault.append(sk)

        contact = profile.contact
        loc_parts = [x for x in [contact.location_city, contact.location_country] if x]
        edu_list: List[Dict[str, Any]] = []
        for ed in profile.education or []:
            start_dt = getattr(ed, "start_date", None)
            end_dt = getattr(ed, "end_date", None)
            date_str = getattr(ed, "date_range", None)
            if not date_str and start_dt:
                s_yr = start_dt.strftime("%Y") if hasattr(start_dt, "strftime") else str(start_dt)
                e_yr = end_dt.strftime("%Y") if (end_dt and hasattr(end_dt, "strftime")) else ("Present" if not end_dt else str(end_dt))
                date_str = f"{s_yr} – {e_yr}"
            edu_list.append(
                {
                    "degree": getattr(ed, "degree", "Degree"),
                    "field_of_study": getattr(ed, "specialization", None) or getattr(ed, "field_of_study", None) or "",
                    "institution": getattr(ed, "institution", ""),
                    "date_range": date_str,
                    "gpa": getattr(ed, "gpa", None),
                }
            )

        context = RetrievedContext(
            candidate_name=contact.full_name,
            candidate_email=contact.email,
            candidate_phone=contact.phone,
            candidate_location=", ".join(loc_parts) if loc_parts else None,
            github_url=contact.github_url,
            linkedin_url=contact.linkedin_url,
            portfolio_url=getattr(contact, "portfolio_url", None),
            orcid_url=getattr(contact, "orcid", None),
            education=edu_list,
            matched_projects=ranked,
            matched_skills=matched_skills,
            missing_from_vault=missing_from_vault,
            all_vault_skills=all_vault_skills,
        )

        session.retrieved_context = context
        session.transition_to(FactoryState.BUILDING_DOCX)
        logger.info(
            "agent2_retrieval_complete",
            session_id=session.session_id,
            projects_count=len(ranked),
            matched_skills=len(matched_skills),
            missing_skills=len(missing_from_vault),
        )
        return AgentResult.success(
            session,
            user_message=(
                f"Agent-2 retrieved {len(ranked)} projects and matched "
                f"{len(matched_skills)}/{len(jd.must_have_skills)} must-have skills."
            ),
        )
