"""
test_eval_harness.py — CVents.AI
Unit and integration test for the Offline Evaluation Benchmark Suite (Phase 8.1).
"""

from pathlib import Path
import pytest

from eval.harness import EvaluationHarness, PROJECTS_DIR, JDS_DIR


def test_eval_dataset_loading() -> None:
    """Tests loading the golden dataset projects and JDs."""
    harness = EvaluationHarness()
    try:
        projects, jds = harness.load_dataset()
        assert len(projects) == 10
        assert len(jds) == 10
    finally:
        harness.cleanup()


def test_eval_single_role_benchmark() -> None:
    """Tests evaluating a single golden role meets all quality thresholds."""
    harness = EvaluationHarness()
    try:
        _, jds = harness.load_dataset()
        first_jd = jds[0]
        res = harness.evaluate_role(first_jd)

        assert res.passed is True
        assert res.groundedness_score >= 0.85
        assert res.anti_ai_score == 1.0
        assert res.ats_extractability_score == 1.0
        assert res.latency_seconds < 5.0
    finally:
        harness.cleanup()


def test_eval_full_benchmark_run() -> None:
    """Tests running the entire golden benchmark suite across 10 roles."""
    harness = EvaluationHarness()
    try:
        summary = harness.run_all()
        assert summary.total_evaluations == 10
        assert summary.passed_evaluations == 10
        assert summary.fact_groundedness_rate == 100.0
        assert summary.anti_ai_trope_compliance_rate == 100.0
        assert summary.ats_extractability_rate == 100.0
        assert summary.target_thresholds_met is True
    finally:
        harness.cleanup()
