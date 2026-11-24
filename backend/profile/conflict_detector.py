"""
conflict_detector.py — CVents.AI
Date Conflict & Deduplication Detector.
Detects contradictions between disparate source documents (e.g. conflicting graduation years)
and flags them as NEEDS_REVIEW for the Human-in-the-Loop review queue.
"""

import re
from typing import Dict, List, Set, Tuple
from pydantic import BaseModel, Field

from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus

YEAR_PATTERN = re.compile(r"\b(19\d{2}|20\d{2})\b")
GRADUATION_KEYWORDS = ("graduated", "graduation", "b.s", "bachelor", "m.s", "master", "ph.d", "degree", "university", "college")


class DateConflict(BaseModel):
    """A detected chronological contradiction between two or more evidence nodes."""

    entity_type: str = Field(description="The domain entity affected, e.g. 'education', 'experience'.")
    conflicting_evidence_ids: List[str] = Field(description="List of EvidenceNode IDs with conflicting claims.")
    claimed_values: List[str] = Field(description="Distinct values claimed across sources.")
    reason: str = Field(description="Human-readable explanation for the Human Review screen.")
    resolution_required: bool = True


class DateConflictDetector:
    """
    Detects contradictory dates (e.g., conflicting graduation years) across ingested documents.
    Acceptance Gate 2.6:
    Two documents claiming graduation year 2024 and 2025 -> both flagged NEEDS_REVIEW.
    """

    @classmethod
    def detect_conflicts(
        cls,
        evidence_nodes: List[EvidenceNode],
    ) -> Tuple[List[DateConflict], Set[str]]:
        """
        Scans evidence nodes for contradictory date claims.
        Returns:
            Tuple[List[DateConflict], Set[node_ids_flagged_needs_review]]
        """
        # Group graduation / education nodes by source document
        education_claims: List[Tuple[EvidenceNode, str, str]] = []  # (node, doc_id, year)

        for node in evidence_nodes:
            text_lower = node.raw_excerpt.lower()
            is_edu = (
                node.claim_type in (ClaimType.DEGREE, ClaimType.DATE, ClaimType.OTHER)
                or any(kw in text_lower for kw in GRADUATION_KEYWORDS)
            )

            if is_edu:
                years = YEAR_PATTERN.findall(node.raw_excerpt)
                if years:
                    # Take latest year mentioned in graduation excerpt as claimed year
                    claimed_year = years[-1]
                    education_claims.append((node, node.source_doc_id, claimed_year))

        conflicts: List[DateConflict] = []
        flagged_node_ids: Set[str] = set()

        # Check if multiple distinct source documents claim different graduation years
        distinct_years_by_doc: Dict[str, Set[str]] = {}
        nodes_by_year: Dict[str, List[str]] = {}

        for node, doc_id, year in education_claims:
            distinct_years_by_doc.setdefault(doc_id, set()).add(year)
            nodes_by_year.setdefault(year, []).append(node.id)

        all_years = list(nodes_by_year.keys())
        if len(all_years) > 1:
            # Different graduation years claimed across documents!
            all_involved_nodes = [nid for nids in nodes_by_year.values() for nid in nids]
            flagged_node_ids.update(all_involved_nodes)

            conflicts.append(
                DateConflict(
                    entity_type="education",
                    conflicting_evidence_ids=all_involved_nodes,
                    claimed_values=sorted(all_years),
                    reason=(
                        f"Conflicting graduation years detected across source documents: "
                        f"{', '.join(sorted(all_years))}. Requires human review."
                    ),
                    resolution_required=True,
                )
            )

        return conflicts, flagged_node_ids
