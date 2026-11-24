"""
backend/intelligence — Job Intelligence and Evidence Matching Pipeline.
"""

from backend.intelligence.gap_detector import GapDetector
from backend.intelligence.gap_guard import (
    FramingSuggestion,
    GapGuard,
    GapValidationReport,
)
from backend.intelligence.jd_analyzer import (
    ExtractedRequirement,
    JDAnalysisPayload,
    JobDescriptionAnalyzer,
)
from backend.intelligence.matcher import EvidenceMatcher

__all__ = [
    "JobDescriptionAnalyzer",
    "JDAnalysisPayload",
    "ExtractedRequirement",
    "EvidenceMatcher",
    "GapDetector",
    "GapGuard",
    "FramingSuggestion",
    "GapValidationReport",
]
