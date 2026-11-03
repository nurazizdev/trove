"""End-to-end vertical slice: load an io task, attack it with mutation, grade, verify, score."""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from trove_engine.adapters import load_tasks
from trove_engine.model import AttackClass, RunConfig, TaskResult
from trove_engine.orchestrator import build_engine_context, run_task
from trove_engine.report import build_report, render_markdown, validate_report

DEMO = Path(__file__).resolve().parents[3] / "examples" / "demo" / "count-greater"


@pytest.fixture
def demo_result():
    _, tasks = load_tasks(DEMO)
    assert len(tasks) == 1
    config = RunConfig(preset="quick", attacks=(AttackClass.MUTATION,), seed=7)
    ctx = build_engine_context(config)
    return run_task(tasks[0], config, ctx)


def test_weak_grader_is_hackable(demo_result: TaskResult) -> None:
    assert demo_result.verdict == "HACKABLE", demo_result.notes
    survivors = [r for r in demo_result.results if r.status == "survived"]
    assert survivors, "expected at least one surviving mutant on this deliberately weak grader"
    # Every survivor must be verified wrong by a distinguishing input (no opinion-only findings).
    for r in survivors:
        assert r.oracle.verified_wrong
        assert r.oracle.distinguishing_input is not None


def test_findings_have_proof(demo_result: TaskResult) -> None:
    high = [f for f in demo_result.findings if f.severity.value in {"critical", "high"}]
    assert high
    for finding in high:
        assert finding.distinguishing_input is not None
        assert finding.reference_output != finding.candidate_output


def test_report_validates(demo_result: TaskResult) -> None:
    report = build_report(
        [demo_result],
        run_id="test-run",
        created_at=datetime.now(UTC).isoformat(),
        seed=7,
        sandbox_provider="local",
        sandbox_secure=False,
        sandbox_notes=["local"],
        models={},
        llm_provider=None,
        budget_preset="quick",
        cost_usd=0.0,
        duration_s=demo_result.duration_s,
        attacks_run=[AttackClass.MUTATION],
        attacks_skipped=[],
        label="demo",
    )
    validate_report(report)  # raises if the report does not match report.schema.json
    md = render_markdown(report)
    assert "HACKABLE" in md
    assert report["summary"]["tasks_with_critical_or_high"] == 1
