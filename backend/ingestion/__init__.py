"""
backend/ingestion — Pre-Flight Ingestion Armor and Parsing Pipeline.
"""

from backend.ingestion.armor import ArmorDecision, ArmorResult, FileIngestionArmor
from backend.ingestion.decompression import DecompressionBombGuard
from backend.ingestion.injection_scrubber import InjectionScrubber, ScrubResult
from backend.ingestion.magic_bytes import check_magic_bytes
from backend.ingestion.pii_scrubber import PIIScrubber

__all__ = [
    "FileIngestionArmor",
    "ArmorResult",
    "ArmorDecision",
    "DecompressionBombGuard",
    "check_magic_bytes",
    "InjectionScrubber",
    "ScrubResult",
    "PIIScrubber",
]
