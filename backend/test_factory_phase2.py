"""
test_factory_phase2.py — Unit tests for Phase 2 (Agent-2 Retriever + Agent-3 DOCX Builder).
Validates empty vault handling, project relevance ranking, missing skill detection,
0-table/0-textbox DOCX XML validation, and locked-file (_v2.docx) fallback.
"""

from pathlib import Path
import shutil
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend.factory import (
    Agent2Retriever,
    Agent3DocxBuilder,
    FactorySession,
    FactoryState,
    IngestedJD,
)
from backend.ingestion.markdown_store import MarkdownProjectStore


class _EmptyStore:
    def get_profile(self):
        return None

    def get_projects(self):
        return []


def _make_ready_session(must_have=None) -> FactorySession:
    session = FactorySession(state=FactoryState.RETRIEVING)
    session.ingested_jd = IngestedJD(
        raw_text="Senior AI Engineer at Anthropic using Python, PyTorch, LangGraph, and Kubernetes.",
        sanitized_text="Senior AI Engineer at Anthropic using Python, PyTorch, LangGraph, and Kubernetes.",
        role_title="Senior AI Engineer",
        company_name="Anthropic",
        seniority="Senior",
        engineering_domain="ML / AI Platform",
        must_have_skills=must_have or ["Python", "PyTorch", "LangGraph", "Kubernetes"],
        nice_to_have_skills=["Docker"],
        ats_keyword_phrases=["retrieval-augmented generation", "model serving"],
        clarified=True,
    )
    return session


def test_agent2_empty_vault_returns_recoverable_error() -> None:
    session = _make_ready_session()
    retriever = Agent2Retriever(store=_EmptyStore())  # type: ignore[arg-type]
    res = retriever.retrieve(session)
    assert not res.ok
    assert res.error_code == "VAULT_EMPTY"
    assert res.recoverable is True
    assert session.state == FactoryState.FAILED


def test_agent2_ranks_projects_and_flags_missing_skills() -> None:
    session = _make_ready_session(["Python", "PyTorch", "LangGraph", "Rust"])
    store = MarkdownProjectStore()
    retriever = Agent2Retriever(store=store)
    res = retriever.retrieve(session)
    assert res.ok and res.data is not None
    ctx = res.data.retrieved_context
    assert ctx is not None
    assert "VARUN CHANDRA KOLA" in ctx.candidate_name.upper()
    assert len(ctx.matched_projects) >= 1
    # Projects should be sorted descending by relevance_score
    scores = [p.relevance_score for p in ctx.matched_projects]
    assert scores == sorted(scores, reverse=True)
    # Rust is not in Varun's vault — must be flagged, never fabricated
    assert "Rust" in ctx.missing_from_vault
    assert "Python" in ctx.matched_skills
    assert session.state == FactoryState.BUILDING_DOCX


def test_agent3_builds_clean_zero_table_docx() -> None:
    session = _make_ready_session(["Python", "PyTorch", "LangGraph"])
    retriever = Agent2Retriever(store=MarkdownProjectStore())
    r2 = retriever.retrieve(session)
    assert r2.ok

    tmp_dir = Path(tempfile.mkdtemp(prefix="cvents_p2_"))
    try:
        builder = Agent3DocxBuilder()
        r3 = builder.build(session, output_dir=tmp_dir, target_pages=2)
        assert r3.ok and r3.data is not None
        art = r3.data.build_artifact
        assert art is not None
        assert art.xml_clean is True
        docx_path = Path(art.docx_path)
        assert docx_path.exists()
        assert docx_path.name == "Varun_Chandra_Kola_Resume.docx"
        assert session.state == FactoryState.SCORING_ATS
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_agent3_locked_file_fallback_to_v2() -> None:
    session = _make_ready_session(["Python", "PyTorch"])
    retriever = Agent2Retriever(store=MarkdownProjectStore())
    assert retriever.retrieve(session).ok

    tmp_dir = Path(tempfile.mkdtemp(prefix="cvents_p2_lock_"))
    try:
        builder = Agent3DocxBuilder()
        real_replace = __import__("os").replace

        def flaky_replace(src, dst):
            if Path(dst).name == "Varun_Chandra_Kola_Resume.docx":
                raise PermissionError("Simulated Word file lock")
            return real_replace(src, dst)

        with patch("backend.factory.agent3_builder.os.replace", side_effect=flaky_replace):
            r3 = builder.build(session, output_dir=tmp_dir, target_pages=2)

        assert r3.ok and r3.data is not None
        art = r3.data.build_artifact
        assert art is not None
        assert Path(art.docx_path).name == "Varun_Chandra_Kola_Resume_v2.docx"
        assert Path(art.docx_path).exists()
        assert any("locked" in w.lower() for w in art.warnings)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    print("=== RUNNING PHASE 2 FACTORY TESTS ===")
    tests = [
        test_agent2_empty_vault_returns_recoverable_error,
        test_agent2_ranks_projects_and_flags_missing_skills,
        test_agent3_builds_clean_zero_table_docx,
        test_agent3_locked_file_fallback_to_v2,
    ]
    for idx, fn in enumerate(tests, 1):
        print(f"{idx}. Running {fn.__name__}...")
        fn()
        print("   PASS")
    print("=== ALL PHASE 2 FACTORY TESTS PASSED ===")
