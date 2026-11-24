"""
matcher.py — CVents.AI
Evidence Matching Engine (Fact Grounding Layer).
Matches target Job Description requirements against candidate real project evidence (projects/*.md)
and profile claims. Categorizes every requirement into:
- DIRECT_MATCH: backed by verified EvidenceNodes
- PARTIAL_MATCH: backed by transferable/adjacent technologies with supporting evidence
- GAP / PREFERRED_GAP: missing requirements with zero evidence (anti-hallucination enforced)
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
import re
from typing import Any, Dict, List, Optional, Set, Tuple
from sqlalchemy import text
from sqlalchemy.engine import Engine

from backend.core.logging import get_logger
from backend.intelligence.gap_detector import GapDetector
from backend.profile.normalizer import SkillNormalizer
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.jobs import (
    JobDescription,
    JobRequirement,
    MatchedRequirement,
    MatchResult,
    MatchType,
    RequirementType,
    RetrievalMethod,
)

logger = get_logger("cvents.intelligence.matcher")

STOP_WORDS = frozenset({
    "a", "an", "and", "architected", "as", "at", "built", "by", "candidate", "cluster",
    "containers", "developer", "development", "engineer", "engineering", "engineered",
    "experience", "expertise", "familiarity", "for", "from", "implemented", "in", "is",
    "junior", "knowledge", "lead", "level", "lowlevel", "management", "of", "on", "or",
    "plus", "position", "production", "proficiency", "proficient", "programming",
    "qualifications", "required", "role", "senior", "similar", "skill", "skills",
    "staff", "system", "systems", "team", "the", "title", "to", "using", "web",
    "with", "year", "years",
})


class EvidenceMatcher:
    """
    Evaluates target job requirements against candidate evidence graph.
    Enforces that semantic similarity alone NEVER produces a direct match.
    """

    def __init__(
        self,
        normalizer: Optional[SkillNormalizer] = None,
        gap_detector: Optional[GapDetector] = None,
        engine: Optional[Engine] = None,
    ) -> None:
        self.normalizer = normalizer or SkillNormalizer()
        self.gap_detector = gap_detector or GapDetector(normalizer=self.normalizer)
        self.engine = engine
        self._next_match_idx = 1

    def _generate_match_id(self) -> str:
        year = datetime.now(timezone.utc).year
        mid = f"MTC-{year}-{self._next_match_idx:04d}"
        self._next_match_idx += 1
        return mid

    def match(
        self,
        job: JobDescription,
        evidence_nodes: List[EvidenceNode],
        profile_id: str = "PRF-2026-0001",
        profile_revision: int = 1,
    ) -> MatchResult:
        """
        Executes deterministic matching of job requirements against verified evidence.
        Acceptance Gate 3.2:
        - Exact skill match -> DIRECT_MATCH with linked EvidenceNode IDs.
        - Transferable concept -> PARTIAL_MATCH with related EvidenceNode IDs.
        - Missing skill -> GAP with truthful explanation (evidence_ids is strictly empty).
        """
        now = datetime.now(timezone.utc)
        logger.info("matching_job_requirements", job_id=job.id, total_evidence=len(evidence_nodes))

        # Index candidate evidence
        candidate_skills: Set[str] = set()
        skill_evidence_map: Dict[str, List[str]] = {}  # canonical_lower -> [evidence_id]

        for node in evidence_nodes:
            # We accept VERIFIED or USER_CONFIRMED nodes
            if node.verification_status not in (VerificationStatus.VERIFIED, VerificationStatus.USER_CONFIRMED):
                continue

            if node.claim_type == ClaimType.TOOL:
                canonical, display, _ = self.normalizer.normalize(node.raw_excerpt)
                c_key = canonical.lower()
                if c_key not in STOP_WORDS:
                    candidate_skills.add(c_key)
                    skill_evidence_map.setdefault(c_key, []).append(node.id)

            # Also index tools mentioned in excerpts
            words = re.findall(r"\b[A-Za-z0-9_+#.-]+\b", node.raw_excerpt)
            for w in words:
                w_clean = w.lower()
                if len(w_clean) < 2 or w_clean in STOP_WORDS:
                    continue
                c_w, _, _ = self.normalizer.normalize(w)
                w_key = c_w.lower()
                if w_key not in STOP_WORDS:
                    candidate_skills.add(w_key)
                    if node.id not in skill_evidence_map.setdefault(w_key, []):
                        skill_evidence_map[w_key].append(node.id)

        direct_matches: List[MatchedRequirement] = []
        partial_matches: List[MatchedRequirement] = []
        mandatory_gaps: List[MatchedRequirement] = []
        preferred_gaps: List[MatchedRequirement] = []

        # Process all requirements
        all_requirements = job.mandatory_requirements + job.preferred_requirements

        for req in all_requirements:
            matched_evidence_ids: List[str] = []
            matched_entity_name: Optional[str] = None

            # 1. Check for DIRECT_MATCH
            # Check keywords
            for kw in req.keywords:
                kw_clean = kw.lower()
                if kw_clean in STOP_WORDS:
                    continue
                kw_canonical, kw_display, _ = self.normalizer.normalize(kw)
                kw_key = kw_canonical.lower()
                if kw_key in candidate_skills and kw_key in skill_evidence_map:
                    matched_evidence_ids.extend(skill_evidence_map[kw_key])
                    matched_entity_name = kw_display

            # Also check normalized text substrings
            if not matched_evidence_ids:
                for c_skill, ev_ids in skill_evidence_map.items():
                    if c_skill in STOP_WORDS or len(c_skill) < 3:
                        continue
                    if re.search(r"\b" + re.escape(c_skill) + r"\b", req.normalized_text, re.IGNORECASE):
                        matched_evidence_ids.extend(ev_ids)
                        _, disp, _ = self.normalizer.normalize(c_skill)
                        matched_entity_name = disp
                        break

            # Deduplicate matched evidence IDs
            matched_evidence_ids = list(dict.fromkeys(matched_evidence_ids))

            if matched_evidence_ids:
                direct_matches.append(
                    MatchedRequirement(
                        requirement_id=req.id,
                        requirement_text=req.raw_text,
                        requirement_type=req.requirement_type,
                        match_type=MatchType.DIRECT_MATCH,
                        retrieval_method=RetrievalMethod.EXACT_KEYWORD,
                        matched_profile_entity=matched_entity_name,
                        evidence_ids=matched_evidence_ids,
                        evidence_verification_status=VerificationStatus.USER_CONFIRMED,
                        similarity_score=1.0,
                    )
                )
                continue

            # 2. Check for PARTIAL_MATCH (Transferable Skills)
            transferable_found = False
            for kw in req.keywords:
                transfer_res = self.gap_detector.find_transferable_match(kw, candidate_skills)
                if transfer_res:
                    _, cand_display = transfer_res
                    cand_key = cand_display.lower()
                    partial_ev_ids = skill_evidence_map.get(cand_key, [])
                    if partial_ev_ids:
                        partial_matches.append(
                            MatchedRequirement(
                                requirement_id=req.id,
                                requirement_text=req.raw_text,
                                requirement_type=req.requirement_type,
                                match_type=MatchType.PARTIAL_MATCH,
                                retrieval_method=RetrievalMethod.SEMANTIC_DENSE,
                                matched_profile_entity=cand_display,
                                evidence_ids=partial_ev_ids,
                                evidence_verification_status=VerificationStatus.USER_CONFIRMED,
                                similarity_score=0.75,
                                gap_explanation=self.gap_detector.explain_gap(req, transferable_tech=cand_display),
                            )
                        )
                        transferable_found = True
                        break

            if transferable_found:
                continue

            # 3. Classify as GAP or PREFERRED_GAP
            if req.requirement_type == RequirementType.MANDATORY:
                mandatory_gaps.append(
                    MatchedRequirement(
                        requirement_id=req.id,
                        requirement_text=req.raw_text,
                        requirement_type=RequirementType.MANDATORY,
                        match_type=MatchType.GAP,
                        retrieval_method=None,
                        matched_profile_entity=None,
                        evidence_ids=[],
                        similarity_score=0.0,
                        gap_explanation=self.gap_detector.explain_gap(req),
                    )
                )
            else:
                preferred_gaps.append(
                    MatchedRequirement(
                        requirement_id=req.id,
                        requirement_text=req.raw_text,
                        requirement_type=RequirementType.PREFERRED,
                        match_type=MatchType.PREFERRED_GAP,
                        retrieval_method=None,
                        matched_profile_entity=None,
                        evidence_ids=[],
                        similarity_score=0.0,
                        gap_explanation=self.gap_detector.explain_gap(req),
                    )
                )

        # 4. Coverage Metrics
        total_mandatory = len(job.mandatory_requirements)
        mandatory_direct = len([m for m in direct_matches if m.requirement_type == RequirementType.MANDATORY])
        mandatory_pct = (mandatory_direct / total_mandatory * 100.0) if total_mandatory > 0 else 100.0

        total_ats = len(job.extracted_ats_keywords)
        ats_matched = 0
        for kw in job.extracted_ats_keywords:
            c_kw, _, _ = self.normalizer.normalize(kw)
            if c_kw.lower() in candidate_skills:
                ats_matched += 1
        ats_pct = (ats_matched / total_ats * 100.0) if total_ats > 0 else 100.0

        match_id = self._generate_match_id()
        match_report = MatchResult(
            id=match_id,
            job_id=job.id,
            profile_id=profile_id,
            profile_revision=profile_revision,
            direct_matches=direct_matches,
            partial_matches=partial_matches,
            mandatory_gaps=mandatory_gaps,
            preferred_gaps=preferred_gaps,
            mandatory_coverage_pct=round(mandatory_pct, 1),
            keyword_coverage_pct=round(ats_pct, 1),
            user_review_status="pending",
            generated_at=now,
        )

        # 5. Persist to DB
        self._persist_match_to_db(match_report)

        logger.info(
            "match_completed",
            match_id=match_report.id,
            direct=len(direct_matches),
            partial=len(partial_matches),
            mandatory_gaps=len(mandatory_gaps),
            preferred_gaps=len(preferred_gaps),
            mandatory_coverage=match_report.mandatory_coverage_pct,
        )
        return match_report

    def _persist_match_to_db(self, report: MatchResult) -> None:
        """Persists MatchResult into SQLite match_results table."""
        if not self.engine:
            return

        try:
            with self.engine.begin() as conn:
                conn.execute(
                    text("""
                        INSERT INTO match_results (
                            id, job_id, profile_id, profile_revision,
                            direct_matches, partial_matches, mandatory_gaps, preferred_gaps,
                            mandatory_coverage_pct, keyword_coverage_pct, user_review_status,
                            generated_at
                        ) VALUES (
                            :id, :job_id, :profile_id, :profile_revision,
                            :direct_matches, :partial_matches, :mandatory_gaps, :preferred_gaps,
                            :mandatory_coverage_pct, :keyword_coverage_pct, :user_review_status,
                            :generated_at
                        )
                        ON CONFLICT(id) DO UPDATE SET
                            mandatory_coverage_pct = excluded.mandatory_coverage_pct,
                            keyword_coverage_pct = excluded.keyword_coverage_pct,
                            direct_matches = excluded.direct_matches,
                            partial_matches = excluded.partial_matches,
                            mandatory_gaps = excluded.mandatory_gaps,
                            preferred_gaps = excluded.preferred_gaps
                    """),
                    {
                        "id": report.id,
                        "job_id": report.job_id,
                        "profile_id": report.profile_id,
                        "profile_revision": report.profile_revision,
                        "direct_matches": json.dumps([m.model_dump() for m in report.direct_matches]),
                        "partial_matches": json.dumps([m.model_dump() for m in report.partial_matches]),
                        "mandatory_gaps": json.dumps([m.model_dump() for m in report.mandatory_gaps]),
                        "preferred_gaps": json.dumps([m.model_dump() for m in report.preferred_gaps]),
                        "mandatory_coverage_pct": report.mandatory_coverage_pct,
                        "keyword_coverage_pct": report.keyword_coverage_pct,
                        "user_review_status": report.user_review_status,
                        "generated_at": report.generated_at.isoformat(),
                    },
                )
        except Exception as e:
            logger.error("failed_persisting_match_to_db", error=str(e))
