"""
backend/ingestion — Pre-Flight Ingestion Armor and Parsing Pipeline.
"""

from backend.ingestion.armor import ArmorDecision, ArmorResult, FileIngestionArmor
from backend.ingestion.decompression import DecompressionBombGuard
from backend.ingestion.magic_bytes import check_magic_bytes

__all__ = [
    "FileIngestionArmor",
    "ArmorResult",
    "ArmorDecision",
    "DecompressionBombGuard",
    "check_magic_bytes",
]
