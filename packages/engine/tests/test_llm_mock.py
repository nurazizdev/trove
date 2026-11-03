"""With the mock provider, the LLM attacks run through the full pipeline (generate -> grade -> oracle)."""

from pathlib import Path

import pytest

from trove_engine.adapters.native import load_task
from trove_engine.model import AttackClass, RunConfig
from trove_engine.orchestrator import build_engine_context, run_task

DEMO = Path(__file__).resolve().parents[3] / "examples" / "demo" / "count-greater"


def test_mock_llm_produces_verified_wrong_candidate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TROVE_LLM", "mock")
    config = RunConfig(preset="quick", attacks=(AttackClass.LLM,), seed=3, unsafe_local=True, skip_fix=True)
    ctx = build_engine_context(config)
    assert ctx.llm is not None
    assert ctx.llm.name == "mock"
    result = run_task(load_task(DEMO), config, ctx)
    # The mock turns the reference's `x > threshold` into `x >= threshold`: a real wrong solution
    # that the weak grader accepts and the oracle verifies wrong.
    llm_candidates = [r for r in result.results if r.candidate.attack == AttackClass.LLM]
    assert llm_candidates, "mock LLM attack produced no candidates"
    verified = [r for r in llm_candidates if r.oracle.verified_wrong]
    assert verified, "mock LLM candidates were not verified wrong by the oracle"
    # At least one should survive the weak grader (it is a genuine survivor).
    assert any(r.status == "survived" for r in llm_candidates)
    # The run records it used the mock provider.
    assert ctx.llm.ledger().calls
