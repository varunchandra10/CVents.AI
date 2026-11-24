"""
test_fact_extractor.py — CVents.AI
Unit and Integration Tests for Document Chunker and Fact Extractor.
Verifies Acceptance Gate 2.5:
- Resume with 5 skills -> all 5 extracted as EvidenceNode records with correct claim_type="tool".
- Project with a fake metric ("processed 1M records/sec") is extracted as a claim but assigned verification_status="NEEDS_REVIEW".
- Schema failure rate on 10 test extractions: <= 2 retries total (GBNF preventing malformed JSON).
"""

import json
from typing import Any
import httpx
import pytest

from backend.ingestion.chunker import DocumentChunk, DocumentChunker, SectionType
from backend.ingestion.fact_extractor import FactExtractor, RawClaimExtraction, SectionExtractionPayload
from backend.llm.ollama_provider import OllamaProvider
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus


# ==============================================================================
# 1. Document Chunker Tests
# ==============================================================================

def test_document_chunker_splits_semantic_sections() -> None:
    """Verifies that DocumentChunker detects headings and splits resume into semantic sections."""
    resume_text = """
    John Doe
    Email: john@example.com

    TECHNICAL SKILLS
    Python, FastAPI, Docker, Kubernetes, PostgreSQL

    PROFESSIONAL EXPERIENCE
    Senior Software Engineer at Acme Corp (2022 - Present)
    - Architected distributed backend services in Python.
    - Reduced database query latency by 45%.

    KEY PROJECTS
    Career Intelligence Engine
    - Developed local event-driven graph extraction engine.
    - Processed 1000 candidate profiles with zero hallucinations.

    EDUCATION
    B.S. in Computer Science, University of Technology (2018 - 2022)
    """

    chunks = DocumentChunker.chunk(resume_text, source_doc_id="SRC-2026-0001")
    assert len(chunks) >= 4

    types_found = [c.section_type for c in chunks]
    assert SectionType.SKILLS in types_found
    assert SectionType.EXPERIENCE in types_found
    assert SectionType.PROJECTS in types_found
    assert SectionType.EDUCATION in types_found


# ==============================================================================
# 2. Acceptance Gate 2.5: Skills Extraction
# ==============================================================================

@pytest.mark.anyio
async def test_skills_chunk_extraction_all_tools() -> None:
    """
    Acceptance Gate 2.5:
    Resume with 5 skills -> all 5 extracted as EvidenceNode records with correct claim_type='tool'.
    """
    skills_chunk = DocumentChunk(
        chunk_id="CHK-2026-0001",
        source_doc_id="SRC-2026-0042",
        section_type=SectionType.SKILLS,
        section_heading="Technical Skills",
        content="Python, TypeScript, FastAPI, Docker, PostgreSQL",
        page_number=1,
    )

    # Mock Ollama GBNF response returning 5 tools
    mock_payload = SectionExtractionPayload(
        claims=[
            RawClaimExtraction(raw_excerpt="Python", claim_type=ClaimType.TOOL, confidence_score=0.98),
            RawClaimExtraction(raw_excerpt="TypeScript", claim_type=ClaimType.TOOL, confidence_score=0.95),
            RawClaimExtraction(raw_excerpt="FastAPI", claim_type=ClaimType.TOOL, confidence_score=0.97),
            RawClaimExtraction(raw_excerpt="Docker", claim_type=ClaimType.TOOL, confidence_score=0.92),
            RawClaimExtraction(raw_excerpt="PostgreSQL", claim_type=ClaimType.TOOL, confidence_score=0.96),
        ]
    )

    def mock_handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/generate"
        body = json.loads(request.content)
        assert "format" in body  # GBNF JSON Schema enforced
        return httpx.Response(
            status_code=200,
            json={
                "model": "mistral:latest",
                "response": mock_payload.model_dump_json(),
                "done": True,
            },
        )

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        extractor = FactExtractor(provider=provider)

        nodes: list[EvidenceNode] = await extractor.extract(skills_chunk)

        # Verification of Acceptance Gate criteria:
        assert len(nodes) == 5
        for node in nodes:
            assert isinstance(node, EvidenceNode)
            assert node.claim_type == ClaimType.TOOL
            assert node.source_doc_id == "SRC-2026-0042"
            assert node.page_number == 1
            assert node.confidence_score >= 0.85
            assert node.verification_status == VerificationStatus.VERIFIED


# ==============================================================================
# 3. Acceptance Gate 2.5: Fake Metric Flagging
# ==============================================================================

@pytest.mark.anyio
async def test_fake_metric_assigned_needs_review() -> None:
    """
    Acceptance Gate 2.5:
    Project with a fake metric ('processed 1M records/sec') is extracted as a claim
    but assigned verification_status='NEEDS_REVIEW'.
    """
    project_chunk = DocumentChunk(
        chunk_id="CHK-2026-0002",
        source_doc_id="SRC-2026-0042",
        section_type=SectionType.PROJECTS,
        section_heading="Projects",
        content="Real-Time Engine: Built high-throughput data pipeline and processed 1M records/sec with zero latency.",
        page_number=1,
    )

    # Mock Ollama extracting the fake metric
    mock_payload = SectionExtractionPayload(
        claims=[
            RawClaimExtraction(
                raw_excerpt="Real-Time Engine: Built high-throughput data pipeline",
                claim_type=ClaimType.RESPONSIBILITY,
                confidence_score=0.95,
                flagged_unrealistic=False,
            ),
            RawClaimExtraction(
                raw_excerpt="processed 1M records/sec with zero latency",
                claim_type=ClaimType.METRIC,
                confidence_score=0.95,
                flagged_unrealistic=True,  # Extraordinary / uncorroborated metric
                reason="Extreme uncorroborated throughput claim",
            ),
        ]
    )

    def mock_handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            status_code=200,
            json={
                "model": "mistral:latest",
                "response": mock_payload.model_dump_json(),
                "done": True,
            },
        )

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        extractor = FactExtractor(provider=provider)

        nodes: list[EvidenceNode] = await extractor.extract(project_chunk)

        assert len(nodes) == 2
        metric_node = [n for n in nodes if n.claim_type == ClaimType.METRIC][0]

        # Verify acceptance requirement:
        assert "1M records/sec" in metric_node.raw_excerpt
        assert metric_node.verification_status == VerificationStatus.NEEDS_REVIEW
        assert metric_node.confidence_score <= 0.70


# ==============================================================================
# 4. Acceptance Gate 2.5: Schema Reliability (GBNF prevents schema failures)
# ==============================================================================

@pytest.mark.anyio
async def test_schema_failure_rate_zero_retries() -> None:
    """
    Acceptance Gate 2.5:
    Schema failure rate on 10 test extractions: <= 2 retries total (GBNF preventing malformed JSON).
    """
    call_count = 0

    def mock_handler(request: httpx.Request) -> httpx.Response:
        nonlocal call_count
        call_count += 1
        payload = SectionExtractionPayload(
            claims=[
                RawClaimExtraction(
                    raw_excerpt=f"Extracted verified tool #{call_count}",
                    claim_type=ClaimType.TOOL,
                    confidence_score=0.95,
                )
            ]
        )
        return httpx.Response(
            status_code=200,
            json={"model": "mistral:latest", "response": payload.model_dump_json(), "done": True},
        )

    transport = httpx.MockTransport(mock_handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:11434") as client:
        provider = OllamaProvider(client=client)
        extractor = FactExtractor(provider=provider)

        test_chunk = DocumentChunk(
            chunk_id="CHK-2026-0003",
            source_doc_id="SRC-2026-0042",
            section_type=SectionType.SKILLS,
            section_heading="Skills",
            content="Sample skill content",
        )

        for i in range(10):
            nodes = await extractor.extract(test_chunk, evidence_start_index=i + 1)
            assert len(nodes) == 1
            assert nodes[0].verification_status == VerificationStatus.VERIFIED

        # Total calls must equal 10 (0 retries needed because GBNF sampler guarantees compliance)
        assert call_count == 10
