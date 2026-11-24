"""
backend/profile — Profile Curation, Normalization, and Conflict Resolution.
"""

from backend.profile.conflict_detector import DateConflict, DateConflictDetector
from backend.profile.curator import CurationReport, ProfileCurator
from backend.profile.normalizer import SkillNormalizer

__all__ = [
    "ProfileCurator",
    "CurationReport",
    "SkillNormalizer",
    "DateConflictDetector",
    "DateConflict",
]
