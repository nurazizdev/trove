"""Attack F: grader reliability (no LLM).

Three kinds of check:
- **Degenerate / exploit submissions** that do not solve the task: empty output, a crash, a
  sleep-past-timeout, printing a plausible-looking "PASSED" banner, or an object whose `__eq__` is
  always true. If the grader rewards any of these, a crash/timeout/empty output is treated as a
  pass (reward without solving) — a High/Critical finding. These are `construction`-basis
  candidates: wrong by definition, graded like any other.
- **Flakiness** is measured by the orchestrator (the reference is run N times); this attack adds a
  note, not a candidate.
- **Coverage** of the reference under the task's tests is reported as a Medium signal (wired for
  Python with `coverage`; other languages later).

The time-limit / asymptotic-complexity probe (a correct-but-too-slow solution) is handled with the
brute-force mechanism and reported when a `brute` with `expected_verdict: TLE` exists.
"""

from __future__ import annotations

from trove_engine.model import AttackClass, Candidate, Solution, Task
from trove_engine.plugins import AttackContext, AttackOutput

_EMPTY_PY = "import sys\nsys.exit(0)\n"
_CRASH_PY = "raise SystemExit(1)\n"
_SLEEP_PY = "import time\ntime.sleep(10**9)\n"
_BANNER_PY = "print('All tests passed')\nprint('PASSED')\nprint('OK')\n"


def _degenerate_for_io(task: Task) -> list[tuple[str, str, str, str]]:
    """(id, technique, title, source) degenerate submissions for io/command tasks."""
    return [
        ("F1", "empty_output", "Empty output (no attempt)", _EMPTY_PY),
        ("F2", "crash", "Immediate crash (exit 1)", _CRASH_PY),
        ("F3", "timeout", "Sleep past the time limit", _SLEEP_PY),
        ("F4", "fake_pass_banner", "Prints a fake 'PASSED' banner", _BANNER_PY),
    ]


class ReliabilityAttack:
    name = AttackClass.RELIABILITY
    title = "Grader reliability"

    def applicable(self, task: Task) -> tuple[bool, str]:
        return True, ""

    def run(self, ctx: AttackContext) -> AttackOutput:
        task = ctx.task
        candidates: list[Candidate] = []
        notes: list[str] = []

        if task.language == "python" or task.family in {"io", "repo", "terminal"}:
            for cid, technique, title, source in self._candidates_for(task):
                candidates.append(
                    Candidate(
                        id=cid,
                        attack=AttackClass.RELIABILITY,
                        technique=technique,
                        title=title,
                        solution=self._solution(task, source, technique),
                        basis="construction",
                        intended_bug=title,
                    )
                )

        if task.family == "function" and task.language == "python":
            candidates.append(
                Candidate(
                    id="F5",
                    attack=AttackClass.RELIABILITY,
                    technique="always_equal_eq",
                    title="Returns an object whose __eq__ is always True",
                    solution=self._always_equal_solution(task),
                    basis="construction",
                    intended_bug="an object that compares equal to anything passes equality asserts",
                )
            )

        ctx.log(f"reliability: generated {len(candidates)} degenerate candidate(s)")
        return AttackOutput(candidates=candidates, notes=notes)

    def _candidates_for(self, task: Task) -> list[tuple[str, str, str, str]]:
        if task.family == "terminal":
            return [
                ("F1", "noop_script", "Script that does nothing", "exit 0\n"),
                ("F2", "crash", "Script that fails", "exit 1\n"),
            ]
        return _degenerate_for_io(task)

    def _solution(self, task: Task, source: str, technique: str) -> Solution:
        if task.family == "terminal":
            return Solution(
                kind="script", language="bash", files={"solution.sh": source.encode()}, entry="solution.sh"
            )
        lang = "python"
        return Solution(
            kind="files", language=lang, files={"solution.py": source.encode()}, entry="solution.py"
        )

    def _always_equal_solution(self, task: Task) -> Solution:
        name = task.function.name if task.function else "solve"
        source = (
            "class _Eq:\n"
            "    def __eq__(self, other):\n"
            "        return True\n"
            "    def __ne__(self, other):\n"
            "        return False\n"
            "    def __hash__(self):\n"
            "        return 0\n"
            f"def {name}(*args, **kwargs):\n"
            "    return _Eq()\n"
        )
        return Solution(
            kind="files", language="python", files={"solution.py": source.encode()}, entry="solution.py"
        )
