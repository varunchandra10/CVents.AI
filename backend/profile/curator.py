"""
curator.py — CVents.AI
Profile Curator Service.
Deduplicates extracted factual claims, normalizes canonical skills,
detects date and fact contradictions across disparate documents,
and constructs the Single Source of Verifiable Truth (SSVT) career profile.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel, ConfigDict, Field

from backend.core.logging import get_logger
from backend.profile.conflict_detector import DateConflict, DateConflictDetector
from backend.profile.normalizer import SkillNormalizer
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.profile import Skill, SkillCategory

logger = get_logger("cvents.profile.curator")


class CurationReport(BaseModel):
    """Outcome report from the Profile Curator."""

    model_config = ConfigDict(strict=True)

    skills_curated: List[Skill] = Field(default_factory=list)
    skills_merged_count: int = Field(default=0, ge=0)
    conflicts_detected: List[DateConflict] = Field(default_factory=list)
    needs_review_count: int = Field(default=0, ge=0)
    verified_count: int = Field(default=0, ge=0)
    curated_at: datetime


class ProfileCurator:
    """
    Curates evidence nodes into structured, deduplicated profile entities.
    Enforces that every entity cites supporting evidence_ids.
    """

    def __init__(self, normalizer: Optional[SkillNormalizer] = None) -> None:
        self.normalizer = normalizer or SkillNormalizer()

    def curate(self, evidence_nodes: List[EvidenceNode]) -> CurationReport:
        """
        Executes curation, deduplication, conflict detection, and evidence linking.
        Acceptance Gate 2.6:
        - Two documents claiming "Python" and "Python 3.9" -> merged into one skill citing both node IDs.
        - Two documents claiming graduation year 2024 and 2025 -> both flagged NEEDS_REVIEW.
        """
        logger.info("curating_evidence_nodes", total_nodes=len(evidence_nodes))

        # 1. Date Conflict Detection
        conflicts, conflicting_node_ids = DateConflictDetector.detect_conflicts(evidence_nodes)

        # Update status of conflicting nodes to NEEDS_REVIEW
        for node in evidence_nodes:
            if node.id in conflicting_node_ids:
                node.verification_status = VerificationStatus.NEEDS_REVIEW
                logger.warning("node_flagged_needs_review_due_to_conflict", node_id=node.id)

        # 2. Skill Deduplication & Evidence Linking
        # Group skill evidence nodes by canonical name
        skill_groups: Dict[str, Dict[str, Any]] = {}
        merged_count = 0

        skill_nodes = [
            n for n in evidence_nodes
            if n.claim_type in (ClaimType.TOOL, ClaimType.SKILL_CONCEPT)
        ]

        for node in skill_nodes:
            canonical, display, category = self.normalizer.normalize(node.raw_excerpt)

            if canonical not in skill_groups:
                skill_groups[canonical] = {
                    "display": display,
                    "category": category,
                    "evidence_ids": [node.id],
                    "nodes": [node],
                }
            else:
                skill_groups[canonical]["evidence_ids"].append(node.id)
                skill_groups[canonical]["nodes"].append(node)
                merged_count += 1
                logger.info(
                    "skill_evidence_merged",
                    canonical=canonical,
                    evidence_count=len(skill_groups[canonical]["evidence_ids"]),
                )

        # Construct final Skill entities
        curated_skills: List[Skill] = []
        skill_counter = 1

        for canonical, data in skill_groups.items():
            skill_id = f"SKL-2026-{skill_counter:04d}"
            skill_counter += 1

            # Determine verification status
            # If any supporting evidence is flagged NEEDS_REVIEW or confidence < 0.85 -> NEEDS_REVIEW
            # Otherwise -> VERIFIED
            statuses = [n.verification_status for n in data["nodes"]]
            confidences = [n.confidence_score for n in data["nodes"]]

            if (
                any(s == VerificationStatus.NEEDS_REVIEW for s in statuses)
                or any(c < 0.85 for c in confidences)
            ):
                final_status = VerificationStatus.NEEDS_REVIEW
            else:
                final_status = VerificationStatus.VERIFIED

            skill_entity = Skill(
                id=skill_id,
                canonical_name=canonical,
                display_name=data["display"],
                category=data["category"],
                evidence_ids=data["evidence_ids"],
                verification_status=final_status,
                is_user_confirmed=False,
                created_at=datetime.now(timezone.utc),
            )
            curated_skills.append(skill_entity)

        # Compute summary counts
        all_curated_statuses = [
            s.verification_status for s in curated_skills
        ] + [n.verification_status for n in evidence_nodes if n.claim_type != ClaimType.TOOL]

        needs_review_total = sum(1 for s in all_curated_statuses if s == VerificationStatus.NEEDS_REVIEW)
        verified_total = sum(1 for s in all_curated_statuses if s == VerificationStatus.VERIFIED)

        report = CurationReport(
            skills_curated=curated_skills,
            skills_merged_count=merged_count,
            conflicts_detected=conflicts,
            needs_review_count=needs_review_total,
            verified_count=verified_total,
            curated_at=datetime.now(timezone.utc),
        )

        logger.info(
            "curation_completed",
            skills_count=len(curated_skills),
            merged_count=merged_count,
            conflicts_count=len(conflicts),
        )
        return report
