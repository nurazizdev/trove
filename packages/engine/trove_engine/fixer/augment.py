"""Augmentation generation, greedy set cover, and native-format emission."""

from __future__ import annotations

from dataclasses import dataclass

from trove_engine.execution import Runner
from trove_engine.model import Augmentation, CandidateResult, Solution, SolutionKind, Task
from trove_engine.oracle.shrink import shrink_input


@dataclass
class _Survivor:
    candidate_id: str
    distinguishing_input: bytes
    solution_files: dict[str, bytes]
    entry: str | None
    language: str
    kind: SolutionKind


def _survivors(results: list[CandidateResult]) -> list[_Survivor]:
    out: list[_Survivor] = []
    for r in results:
        if r.status != "survived" or r.oracle.distinguishing_input is None:
            continue
        sol = r.candidate.solution
        out.append(
            _Survivor(
                candidate_id=r.candidate.id,
                distinguishing_input=r.oracle.distinguishing_input,
                solution_files=sol.files,
                entry=sol.entry,
                language=sol.language,
                kind=sol.kind,
            )
        )
    return out


def build_augmentations(
    task: Task, runner: Runner, results: list[CandidateResult], seed: int = 0
) -> list[Augmentation]:
    """One augmentation per survivor's (shrunk) distinguishing input, with the reference's expected
    output (double-run for determinism, validated), recording which survivors each one kills."""
    survivors = _survivors(results)
    if not survivors:
        return []

    # Precompute each survivor's solution so we can test which inputs kill it.
    survivor_solutions = {
        s.candidate_id: Solution(kind=s.kind, language=s.language, files=s.solution_files, entry=s.entry)
        for s in survivors
    }
    augmentations: list[Augmentation] = []
    for i, surv in enumerate(survivors, start=1):
        shrunk = _shrink(task, runner, surv)
        expected = _reference_output(task, runner, shrunk)
        if expected is None:
            continue  # the reference did not produce a deterministic output; skip this input
        validated = _validate(task, runner, shrunk)
        kills = _survivors_killed(task, runner, shrunk, expected, survivor_solutions)
        augmentations.append(
            Augmentation(
                id=f"AUG-{i}",
                input=shrunk,
                expected=expected,
                kills=tuple(kills),
                validated=validated,
                deterministic=True,
            )
        )
    return augmentations


def _shrink(task: Task, runner: Runner, surv: _Survivor) -> bytes:

    solution = Solution(kind=surv.kind, language=surv.language, files=surv.solution_files, entry=surv.entry)

    def distinguishes(data: bytes) -> bool:
        # A shrunk input must stay in-spec, or the augmentation would test undefined behaviour
        # (e.g. an n that disagrees with the number of values that follow).
        if task.validator is not None:
            v = runner.run_program(task, task.validator, stdin=data)
            if v.exit_code != 0 or v.timed_out:
                return False
        ref = runner.run_many(task, task.reference, [data])[0]
        if ref.status != "ok":
            return False
        cand = runner.run_many(task, solution, [data])[0]
        if cand.status != "ok":
            return True  # candidate faults where the reference is fine: still distinguishing
        return not runner.strict_match(task, ref.output, cand.output)

    return shrink_input(surv.distinguishing_input, distinguishes, family=task.family)


def _reference_output(task: Task, runner: Runner, input_: bytes) -> bytes | None:
    first = runner.run_many(task, task.reference, [input_])[0]
    second = runner.run_many(task, task.reference, [input_])[0]
    if first.status != "ok" or second.status != "ok":
        return None
    if first.output != second.output:
        return None  # non-deterministic reference output; cannot pin an expected value
    return first.output


def _validate(task: Task, runner: Runner, input_: bytes) -> bool:
    if task.validator is None:
        return True
    result = runner.run_program(task, task.validator, stdin=input_)
    return result.exit_code == 0 and not result.timed_out


def _survivors_killed(
    task: Task, runner: Runner, input_: bytes, expected: bytes, solutions: dict[str, Solution]
) -> list[str]:
    """Which survivors a new test on this input would actually reject. Uses the task's OWN grader
    comparator (`outputs_match`), not Trove's strict check: an augmentation becomes an official test
    judged by the grader, so on a task with a lenient checker a survivor the checker still accepts is
    honestly NOT counted as killed (the fix for that is tightening the checker, not adding tests)."""
    killed: list[str] = []
    for cid, solution in solutions.items():
        out = runner.run_many(task, solution, [input_])[0]
        if out.status != "ok":
            killed.append(cid)
            continue
        accepted, _ = runner.outputs_match(task, input_, expected, out.output)
        if not accepted:
            killed.append(cid)
    return killed


def build_fix_set(augmentations: list[Augmentation]) -> list[str]:
    """Greedy set cover: the minimal set of augmentation ids that together kill every survivor that
    any augmentation kills."""
    universe: set[str] = set()
    for aug in augmentations:
        universe.update(aug.kills)
    if not universe:
        return []
    remaining = set(universe)
    chosen: list[str] = []
    pool = {aug.id: set(aug.kills) for aug in augmentations}
    while remaining:
        best_id = max(pool, key=lambda aid: len(pool[aid] & remaining))
        covered = pool[best_id] & remaining
        if not covered:
            break  # nothing left can cover the remainder
        chosen.append(best_id)
        remaining -= covered
        del pool[best_id]
    return chosen


def emit_native_patch(task: Task, augmentations: list[Augmentation], fix_set: list[str]) -> dict[str, bytes]:
    """Emit the fix-set augmentations as new files in the task's native format. Returns a mapping of
    new file path -> content (relative to the task root), ready to apply with `trove fix --apply`."""
    chosen = [a for a in augmentations if a.id in fix_set]
    files: dict[str, bytes] = {}
    for i, aug in enumerate(chosen, start=1):
        tid = f"trove_aug_{i:02d}"
        if task.family == "function":
            # A JSON test case: {"args","kwargs","expected"}.
            import json

            try:
                call = json.loads(aug.input.decode("utf-8"))
                expected = json.loads(aug.expected.decode("utf-8")) if aug.expected.strip() else None
            except (json.JSONDecodeError, UnicodeDecodeError):
                continue
            content = json.dumps({**call, "expected": expected}, indent=2).encode("utf-8")
            path = f"grader/tests/{tid}.json"
        else:
            files[f"grader/tests/{tid}.in"] = aug.input if aug.input.endswith(b"\n") else aug.input + b"\n"
            path = f"grader/tests/{tid}.out"
            content = aug.expected if aug.expected.endswith(b"\n") else aug.expected + b"\n"
        files[path] = content
    return files
