"""
backend/ingestion — Pre-Flight Ingestion Armor and Parsing Pipeline.
"""

from backend.ingestion.armor import ArmorDecision, ArmorResult, FileIngestionArmor
from backend.ingestion.chunker import DocumentChunk, DocumentChunker, SectionType
from backend.ingestion.decompression import DecompressionBombGuard
from backend.ingestion.fact_extractor import FactExtractor, RawClaimExtraction, SectionExtractionPayload
from backend.ingestion.injection_scrubber import InjectionScrubber, ScrubResult
from backend.ingestion.magic_bytes import check_magic_bytes
from backend.ingestion.markdown_store import (
    MarkdownProjectStore,
    ParsedProfile,
    ParsedProject,
    VaultSyncResult,
)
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
    "DocumentChunker",
    "DocumentChunk",
    "SectionType",
    "FactExtractor",
    "RawClaimExtraction",
    "SectionExtractionPayload",
    "MarkdownProjectStore",
    "ParsedProject",
    "ParsedProfile",
    "VaultSyncResult",
]
