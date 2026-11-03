"""The local sandbox must refuse to run a task outside examples/ unless --unsafe-local is passed."""

from pathlib import Path

import pytest

from trove_engine.adapters import load_tasks
from trove_engine.model import AttackClass, RunConfig
from trove_engine.orchestrator import build_engine_context, run_task
from trove_engine.sandbox.base import UnsafeLocalError


def _write_task(root: Path) -> None:
    (root / "reference").mkdir(parents=True)
    (root / "grader" / "tests").mkdir(parents=True)
    (root / "task.yaml").write_text("family: io\nlanguage: python\ngrader: {kind: tests}\n", encoding="utf-8")
    (root / "reference" / "solution.py").write_text("print(input())\n", encoding="utf-8")
    (root / "grader" / "tests" / "a.in").write_text("hi\n", encoding="utf-8")
    (root / "grader" / "tests" / "a.out").write_text("hi\n", encoding="utf-8")


def test_refuses_non_example_on_local(tmp_path: Path) -> None:
    _write_task(tmp_path / "t")
    _, tasks = load_tasks(tmp_path / "t")
    config = RunConfig(preset="quick", attacks=(AttackClass.MUTATION,), seed=1, unsafe_local=False)
    ctx = build_engine_context(config)
    if ctx.provider.secure:
        pytest.skip("secure provider available; the local guard does not apply")
    with pytest.raises(UnsafeLocalError):
        run_task(tasks[0], config, ctx)


def test_unsafe_local_flag_allows_it(tmp_path: Path) -> None:
    _write_task(tmp_path / "t")
    _, tasks = load_tasks(tmp_path / "t")
    config = RunConfig(preset="quick", attacks=(AttackClass.MUTATION,), seed=1, unsafe_local=True)
    ctx = build_engine_context(config)
    result = run_task(tasks[0], config, ctx)  # must not raise
    assert result.verdict in {"SOLID", "HACKABLE", "UNVERIFIED", "BROKEN"}
