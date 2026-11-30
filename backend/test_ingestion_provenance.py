"""
test_ingestion_provenance.py — CareerForge AI
Unit & Integration Tests for Spec Steps 1 through 4:
- Step 1: File discovery, hashing, line counts, duplicate/empty detection (manifest.json)
- Step 2: About-me parsing, profile extraction, and strict line provenance (profile.json, facts/profile.json)
- Step 3: JD breakdown, logic classification, weights, and source excerpts (jd.json)
- Step 4: Project parsing, status tagging (completed/planned), tech usage, metrics, secrets masking, and facts merger
- Line Provenance Resolver: Mapping any bullet point to verified line numbers and blocking planned/abandoned claims
"""

from datetime import datetime, timezone
import json
from pathlib import Path
import shutil
import sys
import tempfile

# Ensure repository root is on sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.ingestion.ingestion_engine import IngestionEngine
from backend.ingestion.markdown_store import MarkdownProjectStore
from backend.generation.docx_renderer import DocxRenderer
from backend.generation.typst_renderer import TypstRenderer
from backend.generation.verifier import IndependentVerifier
from backend.schemas.generation import (
    ApprovalStatus,
    BulletPoint,
    ResumeEntry,
    ResumePayload,
    ResumeSection,
    ResumeTemplate,
)


def test_manifest_creation_and_file_discovery() -> None:
    print("1. Running test_manifest_creation_and_file_discovery...")
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = IngestionEngine(workspace_root=tmp_path)

        # 1. Create valid about_me.md
        about_me = tmp_path / "about_me.md"
        about_me.write_text("# Candidate Name\n**Email**: test@example.com\n**Location**: New York, NY\n", encoding="utf-8")

        # 2. Create valid project
        proj_dir = tmp_path / "projects"
        proj_dir.mkdir()
        proj1 = proj_dir / "01_project.md"
        proj1.write_text("# Project One\n## What I built\nEngineered distributed consensus system.\n", encoding="utf-8")

        # 3. Create exact duplicate project
        proj_dup = proj_dir / "02_duplicate.md"
        proj_dup.write_text("# Project One\n## What I built\nEngineered distributed consensus system.\n", encoding="utf-8")

        # 4. Create empty file
        empty_file = proj_dir / "03_empty.md"
        empty_file.write_text("   \n\n  \n", encoding="utf-8")

        # Create JD file
        jd_file = tmp_path / "jd.md"
        jd_file.write_text("Senior Engineer\nRequirements:\n- 5+ years Go or Python\n", encoding="utf-8")

        manifest = engine.create_manifest(input_dir=tmp_path, jd_path=jd_file)

        assert manifest.has_about_me is True
        assert manifest.has_jd is True
        assert manifest.project_count >= 2
        assert manifest.duplicate_count == 1
        assert manifest.empty_count == 1

        dup_item = next(f for f in manifest.files if f.path.endswith("02_duplicate.md"))
        assert dup_item.status == "duplicate"

        empty_item = next(f for f in manifest.files if f.path.endswith("03_empty.md"))
        assert empty_item.status == "empty"

        about_item = next(f for f in manifest.files if f.path == "about_me.md")
        assert about_item.status == "ok"
        assert about_item.lines == 3
        assert len(about_item.sha256) == 64

    print("   PASS")


def test_about_me_extraction_with_exact_line_provenance() -> None:
    print("2. Running test_about_me_extraction_with_exact_line_provenance...")
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = IngestionEngine(workspace_root=tmp_path)

        about_text = (
            "---\n"
            "name: \"Varun Chandra\"\n"
            "email: \"varun@example.com\"\n"
            "phone: \"+91-9876543210\"\n"
            "location_city: \"Hyderabad\"\n"
            "location_country: \"India\"\n"
            "github_url: \"https://github.com/varun\"\n"
            "linkedin_url: \"https://linkedin.com/in/varun\"\n"
            "---\n"
            "# Varun Chandra\n"
            "**Location**: Hyderabad, India\n"
            "**Email**: varun@example.com\n"
            "**GitHub**: https://github.com/varun\n"
            "**LinkedIn**: https://linkedin.com/in/varun\n"
            "\n"
            "## Career Objective\n"
            "AI Research Engineer specializing in agentic workflows and local inference.\n"
            "\n"
            "## Education\n"
            "- **Degree**: B.Tech in Computer Science\n"
            "- **Institution**: Pondicherry University\n"
            "- **Period**: 2020 - 2024\n"
            "\n"
            "## Core Competencies & Skills\n"
            "- **Languages**: Python, TypeScript, SQL\n"
            "- **AI & Systems**: PyTorch, LangChain, Ollama, Docker\n"
        )
        about_file = tmp_path / "about_me.md"
        about_file.write_text(about_text, encoding="utf-8")

        profile_data, facts = engine.parse_about_me(file_path=about_file, file_id="F00", rel_path="about_me.md")

        assert profile_data.contact.name == "Varun Chandra"
        assert profile_data.contact.email == "varun@example.com"
        assert "Python" in profile_data.skills
        assert len(profile_data.education) == 1
        assert profile_data.education[0].degree == "B.Tech in Computer Science"

        # Verify line provenance for every extracted fact
        file_lines = about_text.splitlines()
        for fact in facts:
            start_l, end_l = fact.lines
            assert 1 <= start_l <= len(file_lines)
            assert 1 <= end_l <= len(file_lines)
            slice_text = "\n".join(file_lines[start_l - 1 : end_l])
            assert fact.excerpt in slice_text, f"Fact {fact.fact_id} excerpt mismatch at lines {fact.lines}"

    print("   PASS")


def test_jd_breakdown_with_logic_and_excerpts() -> None:
    print("3. Running test_jd_breakdown_with_logic_and_excerpts...")
    engine = IngestionEngine()

    jd_text = (
        "Senior Distributed Systems Engineer\n"
        "Location: San Francisco, CA\n"
        "\n"
        "Requirements (Must-Have):\n"
        "- 5+ years building high-throughput backend services in Go or Python.\n"
        "- Deep expertise in distributed consensus protocols (Raft, Paxos).\n"
        "\n"
        "Responsibilities:\n"
        "- Architect low-latency distributed state machines.\n"
        "\n"
        "Nice-to-Have:\n"
        "- Experience with Kubernetes operator development.\n"
    )

    jd_breakdown = engine.parse_jd(jd_text=jd_text)

    assert "Senior Distributed Systems Engineer" in jd_breakdown.title
    assert len(jd_breakdown.requirements) >= 4

    # Check logic on "Go or Python"
    r_any = next(r for r in jd_breakdown.requirements if "Go or Python" in r.text)
    assert r_any.logic == "any_of"
    assert r_any.class_type == "must_have"
    assert r_any.weight == 3.0
    assert "Go" in r_any.keywords
    assert "Python" in r_any.keywords
    assert r_any.source_excerpt in jd_text

    # Check responsibilities weight
    r_resp = next(r for r in jd_breakdown.requirements if "Architect low-latency" in r.text)
    assert r_resp.class_type == "responsibility"
    assert r_resp.weight == 2.0

    # Check preferred weight
    r_pref = next(r for r in jd_breakdown.requirements if "Kubernetes" in r.text)
    assert r_pref.class_type == "preferred"
    assert r_pref.weight == 1.0

    print("   PASS")


def test_project_parsing_planned_features_and_secrets() -> None:
    print("4. Running test_project_parsing_planned_features_and_secrets...")
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = IngestionEngine(workspace_root=tmp_path)

        project_content = (
            "---\n"
            "title: \"Distributed Cache\"\n"
            "date_range: \"2023 - 2024\"\n"
            "repo_url: \"https://github.com/developer/distributed-cache\"\n"
            "---\n"
            "# Distributed Cache Engine\n"
            "\n"
            "## Problem\n"
            "High database contention under peak user traffic.\n"
            "\n"
            "## What I built\n"
            "Engineered an in-memory distributed cache with consistent hashing.\n"
            "\n"
            "## Tech stack\n"
            "- Go: Implemented consistent hashing ring and network RPC layer.\n"
            "- Redis: Utilized as fallback persistent cache.\n"
            "\n"
            "## Results\n"
            "- Sustained 50,000 req/s throughput with sub-2ms p99 latency.\n"
            "- Reduced database read load by 74%.\n"
            "\n"
            "## Planned\n"
            "- Raft consensus integration for multi-master replication.\n"
            "- WebAssembly plugin extension interface.\n"
            "\n"
            "## Links\n"
            "- [GitHub Repository](https://github.com/developer/distributed-cache)\n"
            "- [Local Dev Server](http://localhost:8080/metrics)\n"
            "\n"
            "## Secret Key Test\n"
            "Debug key: sk-abcdef1234567890abcdef1234567890\n"
        )

        p_file = tmp_path / "cache.md"
        p_file.write_text(project_content, encoding="utf-8")

        record, facts = engine.parse_project(
            file_path=p_file,
            file_id="F01",
            rel_path="projects/cache.md",
            proj_idx=1,
        )

        assert record.title == "Distributed Cache Engine"
        assert len(record.tech) == 2
        assert record.tech[0].name == "Go"
        assert "consistent hashing ring" in record.tech[0].usage

        # Check metrics extraction
        assert any(f.category == "metrics" and f.metric_value == 50000.0 for f in facts)
        assert any(f.category == "metrics" and f.metric_value == 74.0 for f in facts)

        # Check planned items status tagging
        planned_facts = [f for f in facts if f.status == "planned"]
        assert len(planned_facts) >= 2
        assert any("Raft consensus integration" in f.text for f in planned_facts)
        assert any("WebAssembly" in f.text for f in planned_facts)

        # Check links: localhost must be excluded
        urls = [l.url for l in record.links]
        assert "https://github.com/developer/distributed-cache" in urls
        assert not any("localhost" in u for u in urls)

        # Check secrets: sk- key must be masked, not present in cleartext
        for f in facts:
            assert "sk-abcdef1234567890abcdef1234567890" not in f.excerpt
            assert "sk-abcdef1234567890abcdef1234567890" not in f.text

        # Test Facts Merger
        facts_store = engine.merge_facts(profile_facts=[], project_facts_list=[facts])
        assert len(facts_store.facts) == len(facts)
        assert len(facts_store.by_status["planned"]) >= 2
        assert len(facts_store.by_status["completed"]) >= 5

    print("   PASS")


def test_bullet_provenance_verification_and_planned_blocker() -> None:
    print("5. Running test_bullet_provenance_verification_and_planned_blocker...")
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = IngestionEngine(workspace_root=tmp_path)

        about_file = tmp_path / "about_me.md"
        about_file.write_text("# Candidate\n## Education\n- **Degree**: BS CS\n", encoding="utf-8")

        p_file = tmp_path / "projects" / "test.md"
        p_file.parent.mkdir()
        p_file.write_text(
            "# Test Project\n"
            "## What I built\n"
            "- Built high-throughput telemetry engine.\n"
            "## Planned\n"
            "- Future GPU acceleration with CUDA.\n",
            encoding="utf-8",
        )

        _, prof, _, projs, facts_store = engine.run_ingestion_pipeline(
            input_dir=tmp_path,
            output_dir=tmp_path / "out",
            about_me_filename="about_me.md",
        )

        # 1. Valid completed bullet
        completed_fact = next(f for f in facts_store.facts.values() if "telemetry engine" in f.text)
        res_valid = engine.verify_bullet_provenance(
            bullet_id="BLT-01",
            bullet_text="Built high-throughput telemetry engine.",
            cited_fact_ids=[completed_fact.fact_id],
            facts_store=facts_store,
            input_root=tmp_path,
        )
        assert res_valid.is_supported is True
        assert res_valid.has_planned_or_abandoned_claims is False
        assert len(res_valid.line_numbers) == 1

        # 2. Invalid bullet claiming PLANNED work (must fail with has_planned_or_abandoned_claims=True)
        planned_fact = next(f for f in facts_store.facts.values() if "GPU acceleration" in f.text)
        res_planned = engine.verify_bullet_provenance(
            bullet_id="BLT-02",
            bullet_text="Accelerated processing with CUDA and GPU parallelism.",
            cited_fact_ids=[planned_fact.fact_id],
            facts_store=facts_store,
            input_root=tmp_path,
        )
        assert res_planned.is_supported is False
        assert res_planned.has_planned_or_abandoned_claims is True
        assert "planned" in (res_planned.verification_error or "").lower()

        # 3. Invalid bullet citing non-existent fact ID
        res_nonexistent = engine.verify_bullet_provenance(
            bullet_id="BLT-03",
            bullet_text="Engineered custom compiler backend.",
            cited_fact_ids=["PR99-999"],
            facts_store=facts_store,
            input_root=tmp_path,
        )
        assert res_nonexistent.is_supported is False
        assert "does not exist" in (res_nonexistent.verification_error or "")

    print("   PASS")


def test_independent_verifier_blocks_planned_feature_bullets() -> None:
    print("6. Running test_independent_verifier_blocks_planned_feature_bullets...")
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir)
        engine = IngestionEngine(workspace_root=tmp_path)

        about_file = tmp_path / "about_me.md"
        about_file.write_text("# Candidate\n**Email**: cand@example.com\n", encoding="utf-8")

        p_file = tmp_path / "projects" / "test.md"
        p_file.parent.mkdir()
        p_file.write_text(
            "# Test Project\n"
            "## What I built\n"
            "- Implemented Raft consensus in Go.\n"
            "## Planned\n"
            "- Multi-region distributed transaction coordinator.\n",
            encoding="utf-8",
        )

        _, _, _, _, facts_store = engine.run_ingestion_pipeline(
            input_dir=tmp_path,
            output_dir=tmp_path / "out",
            about_me_filename="about_me.md",
        )

        now = datetime.now(timezone.utc)
        planned_fact = next(f for f in facts_store.facts.values() if f.status == "planned")

        # Create resume payload that illegitimately cites planned work
        bullet = BulletPoint(
            id="BLT-2026-0001",
            text="Engineered multi-region distributed transaction coordinator.",
            action_verb="Engineered",
            primary_evidence_id=planned_fact.fact_id,
            fact_ids=[planned_fact.fact_id],
        )

        payload = ResumePayload(
            id="RSM-2026-0001",
            job_id="JOB-2026-0001",
            profile_id="PRF-2026-0001",
            profile_revision=1,
            match_result_id="MAT-2026-0001",
            template=ResumeTemplate.STUDENT_TECHNICAL,
            candidate_name="Candidate",
            candidate_email="cand@example.com",
            sections=[
                ResumeSection(
                    section_name="Technical Skills",
                    display_order=1,
                    free_text="• Core: Go, Distributed Systems",
                ),
                ResumeSection(
                    section_name="Projects",
                    display_order=2,
                    entries=[
                        ResumeEntry(
                            title="Test Project",
                            bullets=[bullet],
                        )
                    ],
                )
            ],
            targeted_keywords=["Go"],
            keywords_covered=["Go"],
            generation_model="test",
            generation_temperature=0.0,
            generated_at=now,
            approval_status=ApprovalStatus.PENDING,
        )

        # Render real valid docx and pdf files
        docx_path = tmp_path / "test.docx"
        pdf_path = tmp_path / "test.pdf"

        typst_renderer = TypstRenderer()
        docx_renderer = DocxRenderer()
        typst_src = typst_renderer.render_resume_typst(payload)
        typst_renderer.compile_to_pdf(typst_src, pdf_path)
        docx_renderer.render_resume_docx(payload, docx_path)

        verifier = IndependentVerifier()
        # Verify with facts_store
        report = verifier.verify(
            payload=payload,
            pdf_path=pdf_path,
            docx_path=docx_path,
            facts_store=facts_store,
            input_root=tmp_path,
            check_link_reachability=False,
        )

        # The verifier MUST block this bullet because it cites a planned feature!
        planned_findings = [f for f in report.findings if "planned" in f.detail.lower()]
        assert len(planned_findings) >= 1
        assert planned_findings[0].severity == "blocker"
        assert report.passed is False

    print("   PASS")


def main() -> None:
    print("=== RUNNING INGESTION & PROVENANCE TRACKING UNIT TESTS ===")
    test_manifest_creation_and_file_discovery()
    test_about_me_extraction_with_exact_line_provenance()
    test_jd_breakdown_with_logic_and_excerpts()
    test_project_parsing_planned_features_and_secrets()
    test_bullet_provenance_verification_and_planned_blocker()
    test_independent_verifier_blocks_planned_feature_bullets()
    print("\n=== ALL INGESTION & PROVENANCE TESTS PASSED SUCCESSFULLY ===")


if __name__ == "__main__":
    main()
