"""
verify_pipeline_e2e.py — CVents.AI
End-to-End Verification Script for ATS Resume Generation Pipeline.
Tests all 6 prompts, greedy marginal coverage, dual export (.pdf/.docx/.md),
and the honest tailoring report.
"""

import asyncio
from pathlib import Path
import sys

# Ensure repository root is on sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import docx

from backend.api.routes.generation import (
    GenerateResumeRequest,
    generate_resume,
    get_docx_renderer,
    get_typst_renderer,
)
from backend.ingestion.markdown_store import MarkdownProjectStore

SAMPLE_JD = """
Senior Distributed Systems Engineer
Company: CloudScale Dynamics
Location: San Francisco, CA (Hybrid)

About the Role:
We are looking for a Senior Distributed Systems Engineer to design, implement, and operate
our next-generation telemetry stream ingestion platform and consensus backends.

Requirements (Must-Have):
- 5+ years building high-throughput backend services in Go or Python.
- Deep expertise in distributed consensus protocols (Raft, Paxos, Multi-Paxos).
- Production experience with Kafka event streaming, partitioning, and concurrent worker pools.
- PostgreSQL performance tuning, BRIN/B-tree indexation, and query optimization.
- Linux systems internals, eBPF, and network socket programming.

Nice-to-Have:
- Experience with Kubernetes operator development and Docker containerization.
- gRPC and Protocol Buffers schema design.
- High availability disaster recovery and zero-data-loss multi-region architectures.

Responsibilities:
- Architect low-latency distributed state machine replication engines with linearizable reads.
- Optimize telemetry ingestion consumer pipelines handling 100k+ events/sec.
- Collaborate with infrastructure and platform engineering teams.
"""


async def main() -> None:
    print("=== STARTING END-TO-END ATS RESUME PIPELINE VERIFICATION ===")

    # 1. Initialize dependencies
    vault_store = MarkdownProjectStore()
    vault_store.load_all(projects_dir="projects", about_me_path="about_me.md")
    print(f"[OK] Vault store loaded {len(vault_store.get_projects())} projects and {len(vault_store.get_evidence_nodes())} evidence nodes.")

    # 2. Test Greedy Marginal Coverage
    matched = vault_store.match_evidence_to_jd(
        jd_text=SAMPLE_JD,
        target_skills=["Go", "Raft", "Kafka", "PostgreSQL", "Kubernetes", "Linux"],
        limit_projects=3,
    )
    print(f"[OK] Greedy Marginal Coverage selected {len(matched)} projects:")
    for p in matched:
        print(f"     - {p['title']} (Score: {p.get('score', 0)}): matched {p.get('matched_skills', [])}")

    # 3. Execute generate_resume pipeline
    typst_renderer = get_typst_renderer()
    docx_renderer = get_docx_renderer()

    req = GenerateResumeRequest(
        job_id="JOB-CLOUDSCALE-2026",
        candidate_name="Alex Mercer",
        candidate_email="alex.mercer@example.com",
        company_name="CloudScale Dynamics",
        role_title="Senior Distributed Systems Engineer",
        jd_text=SAMPLE_JD,
        generate_cover_letter=True,
        output_dir="./output",
    )

    print("\n[INFO] Invoking generate_resume endpoint (Prompt 1 -> 2 -> 3 -> 4 -> 5 -> 6)...")
    resp = await generate_resume(
        payload=req,
        vault_store=vault_store,
        typst_renderer=typst_renderer,
        docx_renderer=docx_renderer,
    )

    print("\n=== PIPELINE EXECUTION COMPLETED SUCCESSFULLY ===")
    print(f"Candidate: {resp.candidate_name} ({resp.candidate_email})")
    print(f"Role: {req.role_title} at {req.company_name}")
    print(f"Summary: {resp.professional_summary}")
    print(f"Total Bullets Generated: {resp.bullet_count}")
    print(f"Targeted Keywords: {resp.targeted_keywords}")

    print("\n--- Generated Output Artifacts ---")
    print(f"Resume PDF: {resp.pdf_path}")
    print(f"Resume DOCX: {resp.docx_path}")
    print(f"Resume Markdown: {resp.markdown_path}")
    print(f"Cover Letter PDF: {resp.cover_letter_pdf_path}")
    print(f"Cover Letter DOCX: {resp.cover_letter_docx_path}")
    print(f"Cover Letter Markdown: {resp.cover_letter_markdown_path}")
    print(f"Tailoring Report: {resp.tailoring_report_path}")

    # 4. Verify all files exist on disk and have non-zero size
    all_files = [
        resp.pdf_path,
        resp.docx_path,
        resp.markdown_path,
        resp.cover_letter_pdf_path,
        resp.cover_letter_docx_path,
        resp.cover_letter_markdown_path,
        resp.tailoring_report_path,
    ]

    print("\n--- Verifying File Integrity on Disk ---")
    for fpath in all_files:
        assert fpath is not None, "File path is None!"
        p = Path(fpath)
        assert p.exists(), f"File does not exist: {p}"
        size = p.stat().st_size
        assert size > 0, f"File is empty: {p}"
        print(f"[VERIFIED] {p.name} ({size} bytes)")

    # 5. Verify Word Documents open cleanly with python-docx
    doc_resume = docx.Document(resp.docx_path)
    assert len(doc_resume.paragraphs) > 5, "Resume DOCX has too few paragraphs"
    print(f"[VERIFIED] Resume DOCX structure valid ({len(doc_resume.paragraphs)} paragraphs)")

    doc_cl = docx.Document(resp.cover_letter_docx_path)
    assert len(doc_cl.paragraphs) >= 6, "Cover Letter DOCX has too few paragraphs"
    print(f"[VERIFIED] Cover Letter DOCX structure valid ({len(doc_cl.paragraphs)} paragraphs)")

    # 6. Verify ATS Gap Report
    gap_rep = resp.ats_gap_report
    assert gap_rep is not None, "ATS gap report missing"
    print(f"\n--- ATS Gap Report Summary ---")
    print(f"Match Score: {gap_rep.get('ats_match_percentage')}%")
    print(f"Matched Skills: {gap_rep.get('matched_skills')}")
    print(f"Missing Must-Have: {gap_rep.get('missing_must_have')}")
    print(f"Verdict: {gap_rep.get('summary_verdict')}")

    # 7. Print Tailoring Report Snippet
    t_report_content = Path(resp.tailoring_report_path).read_text(encoding="utf-8")
    print("\n--- Tailoring Report Preview ---")
    print("\n".join(t_report_content.splitlines()[:25]))
    print("...")

    print("\n=== ALL PIPELINE CHECKS PASSED WITH ZERO ERRORS ===")


if __name__ == "__main__":
    asyncio.run(main())
