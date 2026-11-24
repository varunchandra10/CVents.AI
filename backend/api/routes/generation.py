"""
generation.py — CVents.AI
API Router for Document Rendering, Export, and Evidence Traceability (Phase 6.3).
Provides endpoints to compile Typst PDFs, export DOCX/Markdown, and inspect
evidence links for generated resumes and cover letters.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field

from backend.core.config import Settings, get_settings
from backend.core.logging import get_logger
from backend.generation.docx_renderer import DocxRenderer
from backend.generation.typst_renderer import TypstRenderer
from backend.schemas.generation import (
    ApprovalStatus,
    BulletPoint,
    CoverLetterPayload,
    ResumePayload,
    ResumeSection,
)

router = APIRouter(prefix="/generation", tags=["Generation & Preview"])
logger = get_logger("cvents.api.routes.generation")

# Shared renderer instances
_TYPST_RENDERER: Optional[TypstRenderer] = None
_DOCX_RENDERER: Optional[DocxRenderer] = None


def get_typst_renderer() -> TypstRenderer:
    global _TYPST_RENDERER
    if _TYPST_RENDERER is None:
        _TYPST_RENDERER = TypstRenderer()
    return _TYPST_RENDERER


def get_docx_renderer() -> DocxRenderer:
    global _DOCX_RENDERER
    if _DOCX_RENDERER is None:
        _DOCX_RENDERER = DocxRenderer()
    return _DOCX_RENDERER


# ==============================================================================
# Sample Evidence & Artifacts Provider (For Showcase and Evaluation)
# ==============================================================================

SAMPLE_EVIDENCE: Dict[str, Dict[str, Any]] = {
    "EVD-2026-0001": {
        "evidence_id": "EVD-2026-0001",
        "project_file": "projects/raft_distributed_consensus.md",
        "line_range": "L42-L58",
        "claim_type": "ARCHITECTURE",
        "requirement_id": "REQ-2026-0001",
        "requirement_text": "Experience with Go and distributed consensus algorithms (Raft).",
        "source_excerpt": (
            "Architected a Raft consensus engine in Go implementing leader election, "
            "log compaction, and randomized election timeouts. Handled simulated network partitions "
            "across 5 nodes with zero split-brain incidents."
        ),
        "entailment_score": 0.96,
        "anti_ai_tropes_detected": 0,
        "status": "DIRECT_MATCH",
    },
    "EVD-2026-0002": {
        "evidence_id": "EVD-2026-0002",
        "project_file": "projects/telemetry_stream_gateway.md",
        "line_range": "L18-L34",
        "claim_type": "CONCURRENCY_MODEL",
        "requirement_id": "REQ-2026-0002",
        "requirement_text": "High-throughput Kafka streaming and concurrent queue pipelines.",
        "source_excerpt": (
            "Engineered concurrent Kafka consumers using worker pools and buffered channels; "
            "processed 140,000 telemetry events per second while maintaining p99 processing latency below 12ms."
        ),
        "entailment_score": 0.93,
        "anti_ai_tropes_detected": 0,
        "status": "DIRECT_MATCH",
    },
    "EVD-2026-0003": {
        "evidence_id": "EVD-2026-0003",
        "project_file": "projects/query_engine_optimization.md",
        "line_range": "L65-L81",
        "claim_type": "METRIC",
        "requirement_id": "REQ-2026-0003",
        "requirement_text": "PostgreSQL query optimization, partitioning, and schema tuning.",
        "source_excerpt": (
            "Optimized analytical queries by introducing BRIN indexation on timestamp series "
            "and range partitioning on tenant IDs, reducing p99 analytical query latency from 840ms to 62ms."
        ),
        "entailment_score": 0.94,
        "anti_ai_tropes_detected": 0,
        "status": "DIRECT_MATCH",
    },
}


class RenderPdfRequest(BaseModel):
    candidate_name: str = "Alex Mercer"
    candidate_email: str = "alex.mercer@example.com"
    candidate_phone: Optional[str] = "+1 (555) 234-5678"
    candidate_location: Optional[str] = "San Francisco, CA"
    candidate_github: Optional[str] = "github.com/alexmercer"
    candidate_linkedin: Optional[str] = "linkedin.com/in/alexmercer"
    professional_summary: str = (
        "Distributed systems engineer with 6+ years designing fault-tolerant consensus engines, "
        "high-throughput streaming pipelines, and low-latency storage backends."
    )
    sections: List[Dict[str, Any]] = Field(default_factory=list)


@router.get("/showcase-data")
async def get_showcase_data() -> Dict[str, Any]:
    """
    Returns populated generation artifacts and evidence mappings for the review showcase.
    """
    resume_payload = {
        "candidate_name": "Alex Mercer",
        "candidate_email": "alex.mercer@example.com",
        "candidate_phone": "+1 (555) 234-5678",
        "candidate_location": "San Francisco, CA",
        "candidate_github": "github.com/alexmercer",
        "candidate_linkedin": "linkedin.com/in/alexmercer",
        "professional_summary": (
            "Distributed systems engineer with 6+ years building consensus engines, "
            "Kafka streaming telemetry pipelines, and high-throughput query backends."
        ),
        "sections": [
            {
                "title": "Projects & Systems Experience",
                "bullets": [
                    {
                        "text": "Architected Raft consensus engine in Go with leader election and log compaction, handling 5-node network partitions with zero split-brain state divergence.",
                        "primary_evidence_id": "EVD-2026-0001",
                        "claim_type": "ARCHITECTURE",
                    },
                    {
                        "text": "Engineered concurrent Kafka consumers using worker pools and buffered channels, processing 140,000 events/sec at sub-12ms p99 latency.",
                        "primary_evidence_id": "EVD-2026-0002",
                        "claim_type": "CONCURRENCY_MODEL",
                    },
                    {
                        "text": "Restructured PostgreSQL telemetry schema with BRIN indexes and range partitioning, reducing p99 analytical query latency from 840ms to 62ms.",
                        "primary_evidence_id": "EVD-2026-0003",
                        "claim_type": "METRIC",
                    },
                ],
            },
            {
                "title": "Technical Skills",
                "bullets": [
                    {
                        "text": "Languages & Protocols: Go, Python, C++, SQL, gRPC, Protobuf, Raft, HTTP/2.",
                        "primary_evidence_id": "EVD-2026-0001",
                        "claim_type": "IMPLEMENTATION",
                    },
                    {
                        "text": "Storage & Infrastructure: Kafka, PostgreSQL, Redis, Docker, Kubernetes, Linux eBPF.",
                        "primary_evidence_id": "EVD-2026-0002",
                        "claim_type": "IMPLEMENTATION",
                    },
                ],
            },
        ],
    }

    cover_letter_payload = {
        "candidate_name": "Alex Mercer",
        "candidate_email": "alex.mercer@example.com",
        "company_name": "Datadog",
        "role_title": "Principal Distributed Systems Engineer",
        "date_str": "November 24, 2026",
        "opening_paragraph": (
            "I am writing to express my strong interest in the Principal Distributed Systems Engineer position "
            "at Datadog. Having followed Datadog's work on petabyte-scale telemetry streaming, I have focused my "
            "engineering career on building fault-tolerant distributed backends that handle relentless ingestion volume "
            "without compromising consistency."
        ),
        "body_paragraph_1": (
            "In my recent work on a distributed consensus engine (EVD-2026-0001), I implemented Raft from the ground up "
            "in Go, designing strict state-machine replication, log compaction, and randomized election timers. "
            "When validating the engine under chaos-induced network partitions across multi-region clusters, "
            "the system maintained linearizable reads and survived leader isolation without data corruption. "
            "This directly addresses the high availability and zero-data-loss requirements of Datadog's core telemetry ingestion."
        ),
        "body_paragraph_2": (
            "Additionally, scaling our telemetry pipeline (EVD-2026-0002) required designing concurrent Kafka worker pools "
            "that sustained 140,000 events/sec with bounded memory overhead. Combined with tuning PostgreSQL schema partitioning "
            "and BRIN index structures to cut query latency by 92% (EVD-2026-0003), my background aligns directly with the "
            "architectural tradeoffs Datadog navigates daily."
        ),
        "closing_paragraph": (
            "I welcome the opportunity to discuss how my systems engineering experience can help scale Datadog's "
            "next-generation telemetry platform. Thank you for your time and consideration."
        ),
        "evidence_ids_cited": ["EVD-2026-0001", "EVD-2026-0002", "EVD-2026-0003"],
    }

    return {
        "resume": resume_payload,
        "cover_letter": cover_letter_payload,
        "evidence_map": SAMPLE_EVIDENCE,
        "approval_status": "PENDING_REVIEW",
        "anti_ai_linter": {
            "status": "PASSED",
            "banned_tropes_found": 0,
            "robotic_phrases_found": 0,
        },
        "nli_entailment": {
            "average_confidence": 0.943,
            "claims_verified": 3,
            "claims_flagged": 0,
        },
        "ats_score": 98,
    }


@router.post("/export/pdf")
async def export_resume_pdf(
    payload: ResumePayload,
    renderer: TypstRenderer = Depends(get_typst_renderer),
) -> Response:
    """Compiles single-column Typst PDF from ResumePayload."""
    try:
        import tempfile
        typst_source = renderer.render_resume_typst(payload)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
            out_pdf = Path(tmpdir) / "resume.pdf"
            compiled_path, _ = renderer.compile_to_pdf(typst_source, out_pdf)
            pdf_bytes = compiled_path.read_bytes()
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": "attachment; filename=resume.pdf"},
        )
    except Exception as exc:
        logger.error("pdf_export_failed", error=str(exc))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Typst compilation failed: {exc}",
        )


@router.post("/export/markdown")
async def export_markdown(
    payload: ResumePayload,
    renderer: DocxRenderer = Depends(get_docx_renderer),
) -> Dict[str, str]:
    """Renders formatted Markdown from ResumePayload."""
    try:
        md_text = renderer.render_markdown(payload)
        return {"markdown": md_text}
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Markdown rendering failed: {exc}",
        )
