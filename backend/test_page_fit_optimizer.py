"""
test_page_fit_optimizer.py — Unit and integration tests for PageFitOptimizer.
Validates Step 7.6 of RESUME_PIPELINE_SPEC.md.
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pymupdf

from backend.generation.docx_renderer import DocxRenderer
from backend.generation.page_fit_optimizer import PageFitOptimizer
from backend.generation.typst_renderer import TypstRenderer
from backend.schemas.generation import (
    ApprovalStatus,
    BulletPoint,
    ResumeEntry,
    ResumePayload,
    ResumeSection,
    ResumeTemplate,
)


def _make_bullet(
    bid: str,
    text: str,
    priority: int = 2,
    short_text: str | None = None,
) -> BulletPoint:
    return BulletPoint(
        id=bid,
        text=text,
        action_verb="Engineered",
        primary_evidence_id="EVD-2026-0001",
        contains_metric=False,
        priority=priority,
        short_text=short_text,
    )


def _create_sample_payload(num_projects: int = 2, bullets_per_project: int = 5) -> ResumePayload:
    now = datetime.now(timezone.utc)
    sections: list[ResumeSection] = []

    # Education
    sections.append(
        ResumeSection(
            section_name="Education",
            display_order=1,
            entries=[
                ResumeEntry(
                    title="B.S. in Computer Science",
                    organization="Stanford University",
                    date_range="2020 - 2024",
                    sub_details="GPA: 3.9 / 4.0",
                )
            ],
        )
    )

    # Technical Skills
    sections.append(
        ResumeSection(
            section_name="Technical Skills",
            display_order=2,
            free_text=(
                "• Languages: Python, Go, C++, TypeScript, SQL, Bash\n"
                "• Frameworks: PyTorch, FastAPI, React, Docker, Kubernetes\n"
                "• Databases: PostgreSQL, Redis, MongoDB, Pinecone, FAISS"
            ),
        )
    )

    # Projects
    proj_entries = []
    b_counter = 1
    for p_idx in range(1, num_projects + 1):
        blts = []
        for b_idx in range(1, bullets_per_project + 1):
            bid = f"BLT-2026-{b_counter:04d}"
            # Vary priority: later bullets have priority 5 or 4
            prio = 5 if b_idx >= 4 else (4 if b_idx == 3 else 1)
            blt_text = (
                f"Designed and implemented distributed service {p_idx}.{b_idx} with asynchronous message handling, "
                f"failover replication, rate limiting, and end-to-end integration tests yielding high availability."
            )
            short = (
                f"Implemented distributed service {p_idx}.{b_idx} with async messaging, "
                f"failover, and integration tests."
            )
            blts.append(_make_bullet(bid, blt_text, priority=prio, short_text=short))
            b_counter += 1

        proj_entries.append(
            ResumeEntry(
                title=f"Distributed System Architecture {p_idx}",
                organization="Open Source Core Platform",
                date_range=f"202{p_idx} - 202{p_idx+1}",
                tech_stack="Go, Raft, gRPC, Redis, Docker",
                link_url=f"https://github.com/example/project-{p_idx}",
                bullets=blts,
            )
        )

    sections.append(
        ResumeSection(
            section_name="Projects",
            display_order=3,
            entries=proj_entries,
        )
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
        candidate_github="github.com/alexmercer",
        candidate_linkedin="linkedin.com/in/alexmercer",
        professional_summary=(
            "Distributed systems engineer with deep expertise in fault-tolerant consensus, "
            "concurrent Go architectures, and high-throughput telemetry pipelines."
        ),
        sections=sections,
        targeted_keywords=["Go", "Raft", "Distributed Systems", "Docker"],
        keywords_covered=["Go", "Raft", "Distributed Systems", "Docker"],
        generation_model="local-forge-v1",
        generation_temperature=0.0,
        generated_at=now,
        approval_status=ApprovalStatus.PENDING,
    )


def test_optimizer_fits_already_compact_document(tmp_path: Path):
    """If a document already fits on 1 page, 0 pruning changes should be made."""
    payload = _create_sample_payload(num_projects=1, bullets_per_project=2)
    optimizer = PageFitOptimizer()

    final_payload, report, pdf_path, docx_path = optimizer.optimize_fit(
        payload=payload,
        target_pages=1,
        output_dir=tmp_path,
        base_filename="Compact_Resume",
    )

    assert pdf_path.exists()
    assert docx_path.exists()
    assert report.fits is True
    assert report.final_pages == 1
    assert report.status == "passed"
    assert report.iterations_count == 0
    assert len(report.removed_bullet_ids) == 0


def test_optimizer_shrinks_two_page_document_to_one_page(tmp_path: Path):
    """
    A 2-page document with multiple priority 5 and 4 bullets should be
    iteratively shrunk until it fits on exactly 1 page.
    """
    # 4 projects with 4 bullets each will comfortably exceed 1 page initially (2 pages)
    payload = _create_sample_payload(num_projects=4, bullets_per_project=4)
    optimizer = PageFitOptimizer()

    final_payload, report, pdf_path, docx_path = optimizer.optimize_fit(
        payload=payload,
        target_pages=1,
        output_dir=tmp_path,
        base_filename="Fit_1Page_Resume",
    )

    assert pdf_path.exists()
    assert docx_path.exists()

    # Verify PyMuPDF page count matches the report
    doc = pymupdf.open(str(pdf_path))
    actual_pages = len(doc)
    doc.close()

    assert actual_pages == report.final_pages
    assert actual_pages <= 1
    assert report.fits is True
    assert report.status == "passed"
    assert report.iterations_count > 0

    # Ensure layout_report.json was persisted
    report_json_path = tmp_path / "layout_report.json"
    assert report_json_path.exists()
    saved_report = json.loads(report_json_path.read_text(encoding="utf-8"))
    assert saved_report["target_pages"] == 1
    assert saved_report["final_pages"] <= 1
    assert saved_report["fits"] is True


def test_optimizer_protects_single_bullet_entries(tmp_path: Path):
    """
    Spec 7.6 invariant: Never remove an entry in a way that leaves it empty.
    Every project/experience entry must retain at least one bullet.
    """
    payload = _create_sample_payload(num_projects=2, bullets_per_project=2)
    optimizer = PageFitOptimizer()

    final_payload, report, pdf_path, docx_path = optimizer.optimize_fit(
        payload=payload,
        target_pages=1,
        output_dir=tmp_path,
        base_filename="Protected_Entries",
    )

    # Verify each project entry that had bullets still has >= 1 bullet
    for sec in final_payload.sections:
        if sec.section_name == "Projects":
            for ent in sec.entries:
                assert len(ent.bullets) >= 1, f"Project '{ent.title}' was completely drained of bullets!"


def test_optimizer_removes_duplicate_bullets_first(tmp_path: Path):
    """Identical duplicate bullets must be pruned first in Step 1."""
    payload = _create_sample_payload(num_projects=4, bullets_per_project=4)

    # Insert an intentional duplicate bullet
    dup_bullet = _make_bullet(
        "BLT-2026-9999",
        payload.sections[2].entries[0].bullets[0].text,  # exact copy
        priority=1,  # even with priority 1, duplicate should be pruned
    )
    payload.sections[2].entries[1].bullets.append(dup_bullet)

    optimizer = PageFitOptimizer()
    final_payload, report, pdf_path, docx_path = optimizer.optimize_fit(
        payload=payload,
        target_pages=1,
        output_dir=tmp_path,
        base_filename="Deduplicated_Resume",
    )

    actions = [c.action for c in report.changes]
    assert "remove_duplicate" in actions, "Duplicate bullet was not removed!"


if __name__ == "__main__":
    import tempfile
    import sys

    print("=== RUNNING PAGE FIT OPTIMIZER UNIT TESTS ===")
    with tempfile.TemporaryDirectory() as tmp_dir:
        t_path = Path(tmp_dir)
        print("1. Running test_optimizer_fits_already_compact_document...")
        test_optimizer_fits_already_compact_document(t_path / "t1")
        print("   PASS")

        print("2. Running test_optimizer_shrinks_two_page_document_to_one_page...")
        test_optimizer_shrinks_two_page_document_to_one_page(t_path / "t2")
        print("   PASS")

        print("3. Running test_optimizer_protects_single_bullet_entries...")
        test_optimizer_protects_single_bullet_entries(t_path / "t3")
        print("   PASS")

        print("4. Running test_optimizer_removes_duplicate_bullets_first...")
        test_optimizer_removes_duplicate_bullets_first(t_path / "t4")
        print("   PASS")

    print("\n=== ALL PAGE FIT OPTIMIZER TESTS PASSED SUCCESSFULLY ===")
