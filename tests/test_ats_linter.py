"""
test_ats_linter.py — CVents.AI
Unit and Integration Tests for ATS Compliance & Format Linter (Phase 5.2).
Verifies Acceptance Gate Phase 5:
- ATS score report generated with itemized checklist.
- Validation across PDF and DOCX documents.
"""

from datetime import datetime, timezone
from pathlib import Path
import tempfile
import docx
import pytest

from backend.generation.docx_renderer import DocxRenderer
from backend.generation.typst_renderer import TypstRenderer
from backend.guardrails.ats_linter import ATSLinter
from backend.schemas.generation import (
    ApprovalStatus,
    BulletPoint,
    ResumePayload,
    ResumeSection,
    ResumeTemplate,
)
from backend.schemas.guardrails import ATSCheckCode, ATSCheckResult


@pytest.fixture
def ats_linter() -> ATSLinter:
    return ATSLinter()


@pytest.fixture
def valid_resume_payload() -> ResumePayload:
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

    sec_education = ResumeSection(
        section_name="Education",
        display_order=1,
        free_text="B.S. in Computer Science, University of California, Berkeley (2020 - 2024)",
        free_text_evidence_ids=["EVI-EDU-001"],
    )
    sec_skills = ResumeSection(
        section_name="Technical Skills",
        display_order=2,
        free_text="Languages: Go, Python, C++, SQL | Technologies: Docker, Kubernetes, PostgreSQL, Redis",
        free_text_evidence_ids=["EVI-SKL-001"],
    )
    sec_projects = ResumeSection(
        section_name="Projects",
        display_order=3,
        bullets=[b1, b2],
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
        sections=[sec_education, sec_skills, sec_projects],
        targeted_keywords=["Go", "Docker", "PostgreSQL"],
        keywords_covered=["Go", "Docker", "PostgreSQL"],
        generation_model="test-ollama",
        generation_temperature=0.0,
        generated_at=now,
        approval_status=ApprovalStatus.PENDING,
    )


# ==============================================================================
# PDF Linting Tests
# ==============================================================================

def test_ats_linter_pdf_verification(
    ats_linter: ATSLinter, valid_resume_payload: ResumePayload
) -> None:
    """
    Acceptance Gate Phase 5:
    ATS score report generated with itemized checklist for Typst PDF.
    """
    typst_renderer = TypstRenderer()
    typst_source = typst_renderer.render_resume_typst(valid_resume_payload)

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        pdf_path = Path(tmpdir) / "alex_mercer_resume.pdf"
        typst_renderer.compile_to_pdf(typst_source, pdf_path)

        result = ats_linter.lint_file(pdf_path, artifact_type="resume")

        # 1. Structural check of report
        assert isinstance(result, ATSCheckResult)
        assert result.output_format == "pdf"
        assert result.total_checks >= 7
        assert result.failed_error_checks == 0
        assert result.overall_passed is True
        assert result.compliance_score_pct >= 85.0

        # 2. Itemized checklist verification
        check_codes = {c.check_code: c for c in result.checks}
        assert check_codes[ATSCheckCode.TEXT_EXTRACTABLE].passed is True
        assert check_codes[ATSCheckCode.NO_CONTENT_IN_TABLES].passed is True
        assert check_codes[ATSCheckCode.FILE_SIZE_ACCEPTABLE].passed is True
        assert check_codes[ATSCheckCode.NO_SPECIAL_CHARACTERS].passed is True


# ==============================================================================
# DOCX Linting Tests
# ==============================================================================

def test_ats_linter_docx_verification(
    ats_linter: ATSLinter, valid_resume_payload: ResumePayload
) -> None:
    """Verifies that generated DOCX passes ATS checklist with 0 errors."""
    docx_renderer = DocxRenderer()

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        docx_path = Path(tmpdir) / "alex_mercer_resume.docx"
        docx_renderer.render_resume_docx(valid_resume_payload, docx_path)

        result = ats_linter.lint_file(docx_path, artifact_type="resume")

        assert isinstance(result, ATSCheckResult)
        assert result.output_format == "docx"
        assert result.failed_error_checks == 0
        assert result.overall_passed is True
        assert result.compliance_score_pct >= 85.0

        check_codes = {c.check_code: c for c in result.checks}
        assert check_codes[ATSCheckCode.NO_CONTENT_IN_TABLES].passed is True
        assert check_codes[ATSCheckCode.TEXT_EXTRACTABLE].passed is True


def test_ats_linter_detects_tables_in_docx(ats_linter: ATSLinter) -> None:
    """Verifies that a DOCX file containing tables triggers an ATS error."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmpdir:
        bad_docx_path = Path(tmpdir) / "resume_with_table.docx"
        doc = docx.Document()
        doc.add_paragraph("Alex Mercer | alex.mercer@example.com")
        doc.add_paragraph("EDUCATION\nUniversity of California, Berkeley (2020-2024)")
        doc.add_paragraph("EXPERIENCE\nSoftware Engineer at Tech Corp")

        # Add a table (forbidden in strict ATS guidelines)
        table = doc.add_table(rows=2, cols=2)
        table.cell(0, 0).text = "Skill"
        table.cell(0, 1).text = "Level"
        table.cell(1, 0).text = "Python"
        table.cell(1, 1).text = "Advanced"

        doc.save(str(bad_docx_path))

        result = ats_linter.lint_file(bad_docx_path, artifact_type="resume")

        assert result.overall_passed is False
        assert result.failed_error_checks >= 1

        table_check = next(c for c in result.checks if c.check_code == ATSCheckCode.NO_CONTENT_IN_TABLES)
        assert table_check.passed is False
        assert "Found 1 tables" in table_check.message
