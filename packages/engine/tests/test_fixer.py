"""The fixer must produce a valid, minimal fix set that raises the kill rate to 100%."""

from pathlib import Path

from trove_engine.adapters.native import load_task
from trove_engine.execution import make_runner
from trove_engine.fixer import build_fix_set
from trove_engine.fixer.augment import build_augmentations, emit_native_patch
from trove_engine.model import AttackClass, RunConfig
from trove_engine.orchestrator import build_engine_context, run_task
from trove_engine.scoring import kill_rate

DEMO = Path(__file__).resolve().parents[3] / "examples" / "demo" / "count-greater"


def _run(path: Path):
    config = RunConfig(
        preset="quick", attacks=(AttackClass.MUTATION, AttackClass.HARDCODE), seed=7, unsafe_local=True
    )
    return config, run_task(load_task(path), config, build_engine_context(config))


def test_fix_set_covers_survivors_and_is_minimal() -> None:
    _, result = _run(DEMO)
    survivors = {r.candidate.id for r in result.results if r.status == "survived"}
    assert survivors, "demo must have survivors to fix"
    assert result.augmentations
    covered = {cid for aug in result.augmentations if aug.id in result.fix_set for cid in aug.kills}
    assert survivors <= covered, "the fix set must kill every survivor"
    # Minimality: dropping any one augmentation must leave a survivor uncovered.
    for drop in result.fix_set:
        reduced = {
            cid
            for aug in result.augmentations
            if aug.id in result.fix_set and aug.id != drop
            for cid in aug.kills
        }
        assert not (survivors <= reduced), f"fix set is not minimal; {drop} is redundant"


def test_apply_raises_kill_rate_to_100(tmp_path: Path) -> None:
    import shutil

    work = tmp_path / "task"
    shutil.copytree(DEMO, work)
    _, result = _run(work)
    before = kill_rate([r for r in result.results if r.candidate.id != "R"])
    assert before is not None
    assert before < 1.0
    patch = emit_native_patch(load_task(work), result.augmentations, result.fix_set)
    assert patch, "expected a non-empty native patch"
    for rel, content in patch.items():
        target = work / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    _, after_result = _run(work)
    after = kill_rate([r for r in after_result.results if r.candidate.id != "R"])
    assert after == 1.0, f"kill rate after fix should be 100%, got {after}"
    assert after_result.verdict == "SOLID"


def test_augmentations_are_in_spec() -> None:
    # Every emitted augmentation input must pass the task's validator (no undefined-behaviour tests).
    config, result = _run(DEMO)
    task = load_task(DEMO)
    assert task.validator is not None
    runner = make_runner(build_engine_context(config).provider, task)
    for aug in result.augmentations:
        if aug.id not in result.fix_set:
            continue
        v = runner.run_program(task, task.validator, stdin=aug.input)
        assert v.exit_code == 0, f"augmentation {aug.id} is out of spec: {aug.input!r}"
    _ = build_fix_set, build_augmentations
