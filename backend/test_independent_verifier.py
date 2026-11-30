"""
test_independent_verifier.py — Unit and integration tests for IndependentVerifier.
Validates Step 8 (Check and Fix) and Step 9 (Deliver) of RESUME_PIPELINE_SPEC.md.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.generation.docx_renderer import DocxRenderer
from backend.generation.typst_renderer import TypstRenderer
from backend.generation.verifier import IndependentVerifier
from backend.schemas.evidence import ClaimType, EvidenceNode, VerificationStatus
from backend.schemas.generation import (
    ApprovalStatus,
    BulletPoint,
    ResumeEntry,
    ResumePayload,
    ResumeSection,
    ResumeTemplate,
)


def _create_test_evidence() -> list[EvidenceNode]:
    now = datetime.now(timezone.utc)
    return [
        EvidenceNode(
            id="EVI-2026-0001",
            source_doc_id="DOC-2026-0001",
            raw_excerpt="Achieved 40% latency reduction and sustained 10k req/s under load.",
            claim_type=ClaimType.METRIC,
            confidence_score=0.95,
            verification_status=VerificationStatus.VERIFIED,
            created_at=now,
        ),
        EvidenceNode(
            id="EVI-2026-0002",
            source_doc_id="DOC-2026-0001",
            raw_excerpt="Implemented Raft consensus algorithm with linearizable read leases across 5 nodes.",
            claim_type=ClaimType.RESPONSIBILITY,
            confidence_score=0.98,
            verification_status=VerificationStatus.VERIFIED,
            created_at=now,
        ),
    ]


def _create_test_payload(bullet_text: str | None = None) -> ResumePayload:
    now = datetime.now(timezone.utc)
    b_text = bullet_text or "Engineered distributed Raft consensus achieving 40% latency reduction and 10k req/s."

    blt = BulletPoint(
        id="BLT-2026-0001",
        action_verb="Engineered",
        text=b_text,
        primary_evidence_id="EVI-2026-0001",
        contains_metric=True,
        metric_value="40%",
        metric_evidence_id="EVI-2026-0001",
        priority=1,
    )

    sections = [
        ResumeSection(
            section_name="Technical Skills",
            display_order=1,
            free_text="• Core: Go, Raft, Distributed Systems, Docker",
        ),
        ResumeSection(
            section_name="Projects",
            display_order=2,
            entries=[
                ResumeEntry(
                    title="Distributed Key-Value Engine",
                    organization="Systems Lab",
                    date_range="2024 - 2025",
                    tech_stack="Go, Raft, gRPC",
                    link_url="https://github.com/example/raft-storage",
                    bullets=[blt],
                )
            ],
        ),
    ]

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
        candidate_github="github.com/alexmercer",
        candidate_linkedin="linkedin.com/in/alexmercer",
        professional_summary="Systems engineer specializing in fault-tolerant distributed storage.",
        sections=sections,
        targeted_keywords=["Go", "Raft", "Distributed Systems"],
        keywords_covered=["Go", "Raft", "Distributed Systems"],
        generation_model="local-forge-v1",
        generation_temperature=0.0,
        generated_at=now,
        approval_status=ApprovalStatus.PENDING,
    )


def test_verifier_passes_on_valid_artifacts(tmp_path: Path):
    """A truthful document with clean single-column DOCX and valid PDF should pass 100%."""
    payload = _create_test_payload()
    evidence = _create_test_evidence()

    typst_renderer = TypstRenderer()
    docx_renderer = DocxRenderer()

    pdf_path = tmp_path / "valid_resume.pdf"
    docx_path = tmp_path / "valid_resume.docx"
    md_path = tmp_path / "valid_resume.md"

    typ_src = typst_renderer.render_resume_typst(payload)
    typst_renderer.compile_to_pdf(typ_src, pdf_path)
    docx_renderer.render_resume_docx(payload, docx_path)
    md_path.write_text(docx_renderer.render_markdown(payload), encoding="utf-8")

    verifier = IndependentVerifier()
    v_report = verifier.verify(
        payload=payload,
        pdf_path=pdf_path,
        docx_path=docx_path,
        evidence_nodes=evidence,
        target_pages=1,
        target_keywords=["Go", "Raft"],
        check_link_reachability=False,
        output_dir=tmp_path,
    )

    assert v_report.passed is True
    assert v_report.blockers_count == 0
    assert (tmp_path / "verification.json").exists()

    # Generate Delivery Report (Step 9)
    rep_path = verifier.generate_delivery_report(
        payload=payload,
        verification=v_report,
        pdf_path=pdf_path,
        docx_path=docx_path,
        md_path=md_path,
        output_path=tmp_path / "report.md",
    )
    assert rep_path.exists()
    content = rep_path.read_text(encoding="utf-8")
    assert "FINAL" in content
    assert "SHA-256" in content


def test_verifier_blocks_unsupported_exact_numbers(tmp_path: Path):
    """
    Spec Step 8 Invariant: A fabricated or mismatched numerical value
    must trigger an exact_values blocker.
    """
    # Bullet claims 99.999% and 500k req/s which are NOT in the cited evidence
    payload = _create_test_payload(
        bullet_text="Engineered distributed consensus achieving 99.999% availability and 500k req/s throughput."
    )
    evidence = _create_test_evidence()

    typst_renderer = TypstRenderer()
    docx_renderer = DocxRenderer()

    pdf_path = tmp_path / "unsupported_num_resume.pdf"
    docx_path = tmp_path / "unsupported_num_resume.docx"

    typ_src = typst_renderer.render_resume_typst(payload)
    typst_renderer.compile_to_pdf(typ_src, pdf_path)
    docx_renderer.render_resume_docx(payload, docx_path)

    verifier = IndependentVerifier()
    v_report = verifier.verify(
        payload=payload,
        pdf_path=pdf_path,
        docx_path=docx_path,
        evidence_nodes=evidence,
        target_pages=1,
        check_link_reachability=False,
        output_dir=tmp_path,
    )

    assert v_report.passed is False
    assert v_report.blockers_count >= 1
    finding_checks = [f.check for f in v_report.findings]
    assert "exact_values" in finding_checks


def test_verifier_blocks_docx_table_or_textbox(tmp_path: Path):
    """
    Spec Step 8 Invariant: Inspects word/document.xml.
    If a table (<w:tbl>) is inserted, it must trigger a docx_structure blocker.
    """
    payload = _create_test_payload()
    evidence = _create_test_evidence()

    typst_renderer = TypstRenderer()
    docx_renderer = DocxRenderer()

    pdf_path = tmp_path / "table_resume.pdf"
    docx_path = tmp_path / "table_resume.docx"

    typ_src = typst_renderer.render_resume_typst(payload)
    typst_renderer.compile_to_pdf(typ_src, pdf_path)
    docx_renderer.render_resume_docx(payload, docx_path)

    # Corrupt DOCX by injecting a table <w:tbl> into word/document.xml
    corrupted_docx = tmp_path / "corrupted_with_table.docx"
    with zipfile.ZipFile(docx_path, "r") as zin:
        with zipfile.ZipFile(corrupted_docx, "w") as zout:
            for item in zin.infolist():
                data = zin.read(item.filename)
                if item.filename == "word/document.xml":
                    # Inject <w:tbl> before </w:body>
                    data = data.replace(b"</w:body>", b"<w:tbl><w:tr><w:tc><w:p/></w:tc></w:tr></w:tbl></w:body>")
                zout.writestr(item, data)

    verifier = IndependentVerifier()
    v_report = verifier.verify(
        payload=payload,
        pdf_path=pdf_path,
        docx_path=corrupted_docx,
        evidence_nodes=evidence,
        target_pages=1,
        check_link_reachability=False,
        output_dir=tmp_path,
    )

    assert v_report.passed is False
    findings_docx = [f for f in v_report.findings if f.check == "docx_structure"]
    assert len(findings_docx) >= 1
    assert "table" in findings_docx[0].detail.lower()


def test_verifier_blocks_dangerous_or_local_urls(tmp_path: Path):
    """
    Spec Step 8 Invariant: Localhost URLs or non-HTTP schemes (file://, javascript:)
    must be blocked.
    """
    payload = _create_test_payload()
    # Add a local host and dangerous file URL
    payload.candidate_github = "http://localhost:3000/repo"
    evidence = _create_test_evidence()

    typst_renderer = TypstRenderer()
    docx_renderer = DocxRenderer()

    pdf_path = tmp_path / "local_url_resume.pdf"
    docx_path = tmp_path / "local_url_resume.docx"

    typ_src = typst_renderer.render_resume_typst(payload)
    typst_renderer.compile_to_pdf(typ_src, pdf_path)
    docx_renderer.render_resume_docx(payload, docx_path)

    verifier = IndependentVerifier()
    v_report = verifier.verify(
        payload=payload,
        pdf_path=pdf_path,
        docx_path=docx_path,
        evidence_nodes=evidence,
        target_pages=1,
        check_link_reachability=False,
        output_dir=tmp_path,
    )

    assert v_report.passed is False
    link_findings = [f for f in v_report.findings if f.check == "link_targets"]
    assert len(link_findings) >= 1
    assert "localhost" in link_findings[0].detail.lower()


if __name__ == "__main__":
    print("=== RUNNING INDEPENDENT VERIFIER UNIT TESTS ===")
    with tempfile.TemporaryDirectory() as tmp_dir:
        t_path = Path(tmp_dir)

        print("1. Running test_verifier_passes_on_valid_artifacts...")
        test_verifier_passes_on_valid_artifacts(t_path / "t1")
        print("   PASS")

        print("2. Running test_verifier_blocks_unsupported_exact_numbers...")
        test_verifier_blocks_unsupported_exact_numbers(t_path / "t2")
        print("   PASS")

        print("3. Running test_verifier_blocks_docx_table_or_textbox...")
        test_verifier_blocks_docx_table_or_textbox(t_path / "t3")
        print("   PASS")

        print("4. Running test_verifier_blocks_dangerous_or_local_urls...")
        test_verifier_blocks_dangerous_or_local_urls(t_path / "t4")
        print("   PASS")

    print("\n=== ALL INDEPENDENT VERIFIER TESTS PASSED SUCCESSFULLY ===")
