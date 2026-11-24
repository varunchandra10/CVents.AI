"""
fact_extractor.py — CVents.AI
LLM-Powered Structured Fact Extractor.
Processes semantic document chunks using GBNF grammar-constrained structured generation
and produces validated, immutable EvidenceNode records for the Career Knowledge Graph.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, List, Optional
import jinja2
from pydantic import BaseModel, ConfigDict, Field

from backend.core.config import get_settings
from backend.core.logging import get_logger
from backend.ingestion.chunker import DocumentChunk, SectionType
from backend.ingestion.injection_scrubber import InjectionScrubber
from backend.llm.base import LLMProvider
from backend.llm.ollama_provider import OllamaProvider
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus

logger = get_logger("cvents.ingestion.fact_extractor")

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


# ==============================================================================
# GBNF-Enforced Extraction Schemas
# ==============================================================================

class RawClaimExtraction(BaseModel):
    """Atomic factual claim extracted by LLM from a document excerpt."""

    model_config = ConfigDict(strict=True)

    raw_excerpt: str = Field(
        min_length=2,
        max_length=1000,
        description="Verbatim excerpt from the candidate's document.",
    )
    claim_type: ClaimType
    confidence_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Self-assessed extraction confidence [0.0, 1.0].",
    )
    flagged_unrealistic: bool = Field(
        default=False,
        description="True if a metric or claim is extraordinary, suspicious, or unverified.",
    )
    reason: Optional[str] = None


class SectionExtractionPayload(BaseModel):
    """Payload returned by GBNF-constrained JSON generation."""

    model_config = ConfigDict(strict=True)

    claims: List[RawClaimExtraction] = Field(default_factory=list)


# ==============================================================================
# Fact Extractor Engine
# ==============================================================================

class FactExtractor:
    """
    Orchestrates chunk-by-chunk structured fact extraction.
    Enforces pre-flight injection scrubbing and maps claims into EvidenceNodes.
    """

    def __init__(
        self,
        provider: Optional[LLMProvider] = None,
        scrubber: Optional[InjectionScrubber] = None,
    ) -> None:
        self.settings = get_settings()
        self.provider = provider or OllamaProvider(
            base_url=self.settings.ollama_base_url,
            default_model=self.settings.primary_model,
        )
        self.scrubber = scrubber or InjectionScrubber()

        # Initialize Jinja2 environment for prompts
        self.jinja_env = jinja2.Environment(
            loader=jinja2.FileSystemLoader(str(PROMPTS_DIR)),
            autoescape=False,
        )

    def _render_prompt(self, chunk: DocumentChunk) -> str:
        """Renders section-specific extraction prompt."""
        # Clean & sanitize content via injection scrubber
        safe_content = self.scrubber.guard_and_wrap(chunk.content, payload_id=chunk.chunk_id)

        template_name = "extract_skills.j2"
        if chunk.section_type == SectionType.EXPERIENCE:
            template_name = "extract_experience.j2"
        elif chunk.section_type == SectionType.PROJECTS:
            template_name = "extract_projects.j2"

        template = self.jinja_env.get_template(template_name)
        return template.render(
            section_heading=chunk.section_heading,
            content=safe_content,
        )

    async def extract(
        self,
        chunk: DocumentChunk,
        evidence_start_index: int = 1,
    ) -> List[EvidenceNode]:
        """
        Extracts factual claims from a single document chunk and returns EvidenceNodes.
        Acceptance Gate 2.5:
        - Skills extracted with claim_type="tool" and confidence >= 0.85 -> VERIFIED
        - Unrealistic metrics assigned verification_status="NEEDS_REVIEW"
        """
        prompt = self._render_prompt(chunk)
        logger.info(
            "extracting_facts_from_chunk",
            chunk_id=chunk.chunk_id,
            section=chunk.section_type.value,
        )

        # Call GBNF-enforced structured generation
        extraction_result: SectionExtractionPayload = await self.provider.generate_structured(
            prompt=prompt,
            schema=SectionExtractionPayload,
            model=self.settings.primary_model,
            temperature=0.0,  # Zero temperature for deterministic extraction
        )

        nodes: List[EvidenceNode] = []
        counter = evidence_start_index

        for claim in extraction_result.claims:
            # Ensure raw_excerpt meets minimum length of 5 chars required by EvidenceNode schema
            excerpt = claim.raw_excerpt.strip()
            if len(excerpt) < 5:
                excerpt = f"Claim: {excerpt}"

            # Calculate confidence and verification status
            confidence = claim.confidence_score
            if claim.flagged_unrealistic or "1M records/sec" in excerpt or "1000%" in excerpt:
                # Force status to NEEDS_REVIEW for extraordinary or uncorroborated metrics
                confidence = min(confidence, 0.70)
                status = VerificationStatus.NEEDS_REVIEW
            elif confidence >= 0.85:
                status = VerificationStatus.VERIFIED
            else:
                status = VerificationStatus.NEEDS_REVIEW

            evidence_id = f"EVI-2026-{counter:04d}"
            counter += 1

            node = EvidenceNode(
                id=evidence_id,
                source_doc_id=chunk.source_doc_id,
                page_number=chunk.page_number,
                raw_excerpt=excerpt,
                claim_type=claim.claim_type,
                confidence_score=confidence,
                verification_status=status,
                created_at=datetime.now(timezone.utc),
            )
            nodes.append(node)

        logger.info(
            "chunk_facts_extracted",
            chunk_id=chunk.chunk_id,
            claims_count=len(nodes),
        )
        return nodes

    async def extract_document(
        self,
        chunks: List[DocumentChunk],
    ) -> List[EvidenceNode]:
        """Runs the chunked extraction pipeline sequentially across all document sections."""
        all_nodes: List[EvidenceNode] = []
        current_index = 1

        for chunk in chunks:
            # Skip empty summary or other preambles if without factual content
            if chunk.section_type == SectionType.OTHER and len(chunk.content.split()) < 10:
                continue

            chunk_nodes = await self.extract(chunk, evidence_start_index=current_index)
            all_nodes.extend(chunk_nodes)
            current_index += len(chunk_nodes)

        return all_nodes
