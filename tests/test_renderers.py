"""
test_renderers.py — CVents.AI
Unit and Integration Tests for ATS-Friendly Typst, DOCX, and Markdown Renderers (Phase 4.4).
Verifies Acceptance Gate Phase 4:
- Typst compiler produces an ATS-grade single-column PDF in under 500ms.
- 100% of text in compiled PDF is extractable via standard text extractors (PyMuPDF).
- DOCX export produces clean single-column documents without nested tables.
- Markdown and Plain-Text exports preserve clean readable text.
"""

from datetime import datetime, timezone
from pathlib import Path
import tempfile
import pytest

from backend.generation.docx_renderer import DocxRenderer
from backend.generation.typst_renderer import TypstRenderer
from backend.schemas.generation import (
    ApprovalStatus,
    BulletPoint,
    CoverLetterPayload,
    ResumePayload,
    ResumeSection,
    ResumeTemplate,
)


@pytest.fixture
def sample_resume_payload() -> ResumePayload:
    now = datetime.now(timezone.utc)
    b1 = BulletPoint(
        id="BLT-2026-0001",
        text="Architected distributed WAL replication engine in Go, reducing replica recovery time by 40%",
        primary_evidence_id="EVI-2026-0001",
        action_verb="Architected",
        contains_metric=True,
        metric_value="40%",
        metric_evidence_id="EVI-2026-0001",
    )
    b2 = BulletPoint(
        id="BLT-2026-0002",
        text="Benchmarked PostgreSQL query execution under 10k concurrent clients to isolate lock contention",
        primary_evidence_id="EVI-2026-0002",
        action_verb="Benchmarked",
        contains_metric=True,
        metric_value="10k",
        metric_evidence_id="EVI-2026-0002",
    )
    b3 = BulletPoint(
        id="BLT-2026-0003",
        text="Containerized legacy monolithic services using Docker and orchestrated multi-region deployments",
        primary_evidence_id="EVI-2026-0003",
        action_verb="Containerized",
        contains_metric=False,
    )

    sec_education = ResumeSection(
        section_name="Education",
        display_order=1,
        free_text="B.S. in Computer Science, University of California, Berkeley (2020 - 2024)",
        free_text_evidence_ids=["EVI-EDU-001"],
    )

    sec_projects = ResumeSection(
        section_name="Projects",
        display_order=2,
        bullets=[b1, b2, b3],
    )

    return ResumePayload(
        id="RSM-2026-0001",
        job_id="JOB-2026-0001",
        profile_id="PRF-2026-0001",
        profile_revision=1,
        match_result_id="MAT-2026-0001",
        template=ResumeTemplate.STUDENT_TECHNICAL,
        candidate_name="Alex Mercer",
        candidate_email="alex.mercer@example.com",
        candidate_phone="+1 (555) 019-2834",
        candidate_location="San Francisco, CA",
        candidate_github="https://github.com/alexmercer",
        candidate_linkedin="https://linkedin.com/in/alexmercer",
        professional_summary=(
            "Systems engineer specialized in distributed consensus protocols, high-concurrency runtimes, "
            "and low-latency database storage engines."
        ),
        sections=[sec_education, sec_projects],
        targeted_keywords=["Go", "Distributed Systems", "Docker", "PostgreSQL"],
        keywords_covered=["Go", "Docker", "PostgreSQL"],
        generation_model="test-ollama",
        generation_temperature=0.0,
        generated_at=now,
        approval_status=ApprovalStatus.PENDING,
    )


@pytest.fixture
def sample_cover_letter_payload() -> CoverLetterPayload:
    return CoverLetterPayload(
        id="CVL-2026-0001",
        job_id="JOB-2026-0001",
        profile_id="PRF-2026-0001",
        profile_revision=1,
        match_result_id="MAT-2026-0001",
        candidate_name="Alex Mercer",
        candidate_email="alex.mercer@example.com",
        hiring_manager_name="Engineering Hiring Team",
        company_name="Datadog",
        role_title="Distributed Systems Engineer",
        opening_paragraph=(
            "I am writing to submit my application for the Distributed Systems Engineer role at Datadog. "
            "Having designed and implemented fault-tolerant storage engines and distributed consensus clusters, "
            "I am eager to contribute to Datadog's large-scale observability backend."
        ),
        body_paragraph=(
            "In my recent work on high-availability storage, I architected a multi-region Raft replication cluster "
            "in Go, reducing recovery failover latency by 40% across distributed nodes. I also benchmarked query "
            "throughput under 10k concurrent connections to identify and resolve kernel-level lock contention. "
            "These experiences honed my ability to make principled architectural tradeoffs between consistency and throughput."
        ),
        closing_paragraph=(
            "I welcome the opportunity to discuss how my systems engineering background and project experience "
            "can support Datadog's data processing pipeline. Thank you for your consideration."
        ),
        evidence_ids_used=["EVI-2026-0001", "EVI-2026-0002"],
        generation_model="test-ollama",
        generated_at=datetime.now(timezone.utc),
    )


# ==============================================================================
# Typst PDF Renderer Tests (Acceptance Gate Phase 4)
# ==============================================================================

def test_typst_resume_compiles_under_500ms(sample_resume_payload: ResumePayload) -> None:
    """
    Acceptance Gate Phase 4:
    Typst compiler produces an ATS-grade single-column PDF in under 500ms.
    """
    renderer = TypstRenderer()
    typst_source = renderer.render_resume_typst(sample_resume_payload)

    assert "Alex Mercer" in typst_source
    assert "Architected distributed WAL replication" in typst_source

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        out_pdf = Path(tmpdir) / "test_resume.pdf"
        compiled_path, elapsed = renderer.compile_to_pdf(typst_source, out_pdf)

        assert compiled_path.exists()
        assert compiled_path.stat().st_size > 1000
        # Performance check: must compile in under 500ms
        assert elapsed < 0.500, f"Compilation took {elapsed:.3f}s, exceeding 500ms threshold!"


def test_typst_resume_text_is_100_percent_extractable(sample_resume_payload: ResumePayload) -> None:
    """
    Acceptance Gate Phase 4:
    100% of text in compiled PDF is extractable via standard text extractors (PyMuPDF).
    """
    renderer = TypstRenderer()
    typst_source = renderer.render_resume_typst(sample_resume_payload)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        out_pdf = Path(tmpdir) / "test_resume_extractable.pdf"
        renderer.compile_to_pdf(typst_source, out_pdf)

        is_extractable, extracted_text = TypstRenderer.verify_pdf_extractability(out_pdf)
        assert is_extractable is True

        # Verify key candidate text appears in the extracted text stream
        assert "Alex Mercer" in extracted_text
        assert "alex.mercer@example.com" in extracted_text
        assert "Architected distributed WAL replication" in extracted_text
        assert "PostgreSQL" in extracted_text


def test_typst_cover_letter_compiles_and_extracts(
    sample_cover_letter_payload: CoverLetterPayload,
) -> None:
    """Verifies that cover letter compiles to clean PDF and extracts correctly."""
    renderer = TypstRenderer()
    typst_source = renderer.render_cover_letter_typst(sample_cover_letter_payload)

    assert "Datadog" in typst_source
    assert "Alex Mercer" in typst_source

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        out_pdf = Path(tmpdir) / "test_cover_letter.pdf"
        compiled_path, elapsed = renderer.compile_to_pdf(typst_source, out_pdf)

        assert compiled_path.exists()
        assert elapsed < 0.500

        is_extractable, extracted_text = TypstRenderer.verify_pdf_extractability(out_pdf)
        assert is_extractable is True
        assert "Datadog" in extracted_text
        assert "Distributed Systems Engineer" in extracted_text


# ==============================================================================
# DOCX Renderer Tests
# ==============================================================================

def test_docx_resume_rendering(sample_resume_payload: ResumePayload) -> None:
    """Verifies that DOCX resume exports cleanly without table traps."""
    renderer = DocxRenderer()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        out_docx = Path(tmpdir) / "test_resume.docx"
        result_path = renderer.render_resume_docx(sample_resume_payload, out_docx)

        assert result_path.exists()
        assert result_path.stat().st_size > 2000

        # Read back document with python-docx
        import docx
        doc = docx.Document(str(result_path))
        # Ensure 0 tables are used (ATS safety rule: standard linear paragraphs only)
        assert len(doc.tables) == 0

        # Verify paragraphs
        all_text = " ".join([p.text for p in doc.paragraphs])
        assert "Alex Mercer" in all_text
        assert "Architected distributed WAL replication" in all_text


def test_docx_cover_letter_rendering(
    sample_cover_letter_payload: CoverLetterPayload,
) -> None:
    """Verifies that DOCX cover letter exports cleanly."""
    renderer = DocxRenderer()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        out_docx = Path(tmpdir) / "test_cover_letter.docx"
        result_path = renderer.render_cover_letter_docx(sample_cover_letter_payload, out_docx)

        assert result_path.exists()
        import docx
        doc = docx.Document(str(result_path))
        all_text = " ".join([p.text for p in doc.paragraphs])
        assert "Datadog" in all_text
        assert "Alex Mercer" in all_text


# ==============================================================================
# Markdown & Plain-Text Renderer Tests
# ==============================================================================

def test_markdown_and_plain_text_rendering(
    sample_resume_payload: ResumePayload,
    sample_cover_letter_payload: CoverLetterPayload,
) -> None:
    """Verifies clean Markdown and Plain Text exports for resumes and cover letters."""
    renderer = DocxRenderer()

    # Resume Markdown
    resume_md = renderer.render_markdown(sample_resume_payload)
    assert "# Alex Mercer" in resume_md
    assert "## Projects" in resume_md
    assert "- Architected distributed WAL replication" in resume_md

    # Resume Plain Text
    resume_txt = renderer.render_plain_text(sample_resume_payload)
    assert "Alex Mercer" in resume_txt
    assert "#" not in resume_txt

    # Cover Letter Markdown
    cvl_md = renderer.render_markdown(sample_cover_letter_payload)
    assert "# Alex Mercer" in cvl_md
    assert "Datadog" in cvl_md

    # Cover Letter Plain Text
    cvl_txt = renderer.render_plain_text(sample_cover_letter_payload)
    assert "Datadog" in cvl_txt
    assert "#" not in cvl_txt
