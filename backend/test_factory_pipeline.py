"""
test_factory_pipeline.py — End-to-end Phase 3 unit/integration tests for the
4-Agent Factory Pipeline (Agent-1 -> Agent-2 -> Agent-3 -> Agent-4 + loop-back).
Uses deterministic regex JD parsing so tests run fast and offline without live LLM calls.
"""

import asyncio
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.factory import (
    Agent1Ingestor,
    Agent2Retriever,
    Agent3DocxBuilder,
    Agent4AtsReviewer,
    FactoryOrchestrator,
    FactoryState,
)
from backend.generation.jd_parser import JDParser
from backend.ingestion.markdown_store import MarkdownProjectStore


class _OfflineJDParser(JDParser):
    """Deterministic JDParser stub that skips network calls in unit tests."""

    async def parse(self, jd_text: str):
        return self._regex_fallback(jd_text)


def _make_orchestrator(tmp_dir: Path) -> FactoryOrchestrator:
    return FactoryOrchestrator(
        agent1=Agent1Ingestor(jd_parser=_OfflineJDParser()),
        agent2=Agent2Retriever(store=MarkdownProjectStore()),
        agent3=Agent3DocxBuilder(),
        agent4=Agent4AtsReviewer(),
        output_dir=tmp_dir,
        db_path=tmp_dir / "test_factory.db",
        target_pages=2,
    )


def test_pipeline_high_ats_passes_directly() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="cvents_p3_pass_"))
    try:
        orch = _make_orchestrator(tmp_dir)
        jd = (
            "Role: Senior AI Engineer\n"
            "Company: Anthropic\n"
            "We are hiring a Senior AI Engineer at Anthropic with expertise in "
            "Python, PyTorch, LangGraph, FastAPI, and Docker."
        )
        res = asyncio.run(orch.start_ingest(jd))
        assert res.ok and res.data is not None
        sess = res.data
        assert sess.state == FactoryState.COMPLETED
        assert sess.ats_review is not None
        assert sess.ats_review.ats_score >= 90.0
        assert sess.ats_review.passed_threshold is True
        assert sess.build_artifact is not None
        assert Path(sess.build_artifact.docx_path).exists()
        assert "ATS Match & Gap Report" in sess.ats_review.report_markdown
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_pipeline_low_ats_asks_questions_and_loops_back_to_agent3() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="cvents_p3_loop_"))
    try:
        orch = _make_orchestrator(tmp_dir)
        jd = (
            "Role: ML Platform Engineer\n"
            "Company: Datadog\n"
            "Looking for an ML Platform Engineer at Datadog skilled in "
            "Python, PyTorch, Kubernetes, and Terraform."
        )
        res = asyncio.run(orch.start_ingest(jd))
        assert res.ok and res.data is not None
        sess = res.data
        assert sess.state == FactoryState.AWAITING_ATS_FEEDBACK
        assert sess.ats_review is not None
        assert sess.ats_review.ats_score < 90.0
        assert len(sess.clarification_questions) >= 1
        assert any(q.agent == "agent-4" for q in sess.clarification_questions)

        # User confirms they used Kubernetes & Terraform and provides a truthful bullet
        res2 = orch.submit_ats_feedback(
            sess.session_id,
            approved_skills=["Kubernetes", "Terraform"],
            notes={
                "Kubernetes": "Containerized and deployed inference microservices on Kubernetes with Terraform IaC."
            },
        )
        assert res2.ok and res2.data is not None
        sess2 = res2.data
        assert sess2.loop_count == 1
        assert sess2.build_artifact is not None
        assert sess2.build_artifact.iteration == 2
        assert sess2.ats_review is not None
        assert sess2.ats_review.ats_score >= 90.0
        assert sess2.state == FactoryState.COMPLETED
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_pipeline_user_declines_ats_updates_passes_as_is() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="cvents_p3_decline_"))
    try:
        orch = _make_orchestrator(tmp_dir)
        jd = (
            "Role: Systems Engineer\n"
            "Company: Cloudflare\n"
            "Seeking a Systems Engineer at Cloudflare with Python, Rust, and eBPF experience."
        )
        res = asyncio.run(orch.start_ingest(jd))
        assert res.ok and res.data is not None
        sess = res.data
        assert sess.state == FactoryState.AWAITING_ATS_FEEDBACK

        res_final = orch.submit_ats_feedback(sess.session_id, pass_as_is=True)
        assert res_final.ok and res_final.data is not None
        assert res_final.data.state == FactoryState.COMPLETED
        assert res_final.data.build_artifact is not None
        assert Path(res_final.data.build_artifact.docx_path).exists()
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_pipeline_max_loops_guard_prevents_infinite_loop() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="cvents_p3_maxloop_"))
    try:
        orch = _make_orchestrator(tmp_dir)
        jd = (
            "Role: Distributed Systems Engineer\n"
            "Company: Stripe\n"
            "Hiring Distributed Systems Engineer at Stripe with Python, Rust, eBPF, Envoy, and Istio."
        )
        res = asyncio.run(orch.start_ingest(jd))
        assert res.ok and res.data is not None
        sess = res.data
        assert sess.state == FactoryState.AWAITING_ATS_FEEDBACK

        # Loop 3 times with unrelated skills so score stays < 90%
        for i in range(3):
            step = orch.submit_ats_feedback(sess.session_id, approved_skills=[f"Skill_{i}"])
            assert step.ok and step.data is not None
            sess = step.data

        assert sess.loop_count == 3
        assert sess.state == FactoryState.COMPLETED
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_orchestrator_invalid_session_id_returns_not_found() -> None:
    tmp_dir = Path(tempfile.mkdtemp(prefix="cvents_p3_notfound_"))
    try:
        orch = _make_orchestrator(tmp_dir)
        res = orch.submit_ats_feedback("non-existent-id", pass_as_is=True)
        assert not res.ok
        assert res.error_code == "SESSION_NOT_FOUND"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    print("=== RUNNING PHASE 3 FACTORY PIPELINE TESTS ===")
    tests = [
        test_pipeline_high_ats_passes_directly,
        test_pipeline_low_ats_asks_questions_and_loops_back_to_agent3,
        test_pipeline_user_declines_ats_updates_passes_as_is,
        test_pipeline_max_loops_guard_prevents_infinite_loop,
        test_orchestrator_invalid_session_id_returns_not_found,
    ]
    for idx, fn in enumerate(tests, 1):
        print(f"{idx}. Running {fn.__name__}...")
        fn()
        print("   PASS")
    print("=== ALL PHASE 3 FACTORY PIPELINE TESTS PASSED ===")
