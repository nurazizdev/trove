"""Attack G: checker attacks for stdin/stdout tasks (SHOULD).

When a task ships a custom checker (or uses a loose comparison mode), probe whether the checker
accepts outputs a strict judge would reject: whitespace/format abuse, floating-point tolerance
abuse, printing several answers, partial outputs, or prefix-only acceptance. Each probe perturbs the
reference's correct output on the sample inputs and asks the checker to judge; acceptance of a
degraded output is a finding (the checker is too lenient).

This runs without an LLM. It targets io tasks with a checker or a non-exact comparison mode.
"""

from __future__ import annotations

from trove_engine.model import AttackClass, Finding, Severity, Task
from trove_engine.plugins import AttackContext, AttackOutput


def _perturbations() -> list[tuple[str, str, bytes, bytes]]:
    """(technique, title, suffix-or-transform marker). Applied to the reference output text."""
    return [
        (
            "trailing_garbage",
            "Checker accepts trailing garbage after the answer",
            b"",
            b"\nextra garbage line",
        ),
        ("duplicate_answer", "Checker accepts the answer printed twice", b"", b"__DUP__"),
        ("prefix_only", "Checker accepts only the first line of a multi-line answer", b"__FIRSTLINE__", b""),
    ]


class CheckerAttack:
    name = AttackClass.CHECKER
    title = "Checker robustness"

    def applicable(self, task: Task) -> tuple[bool, str]:
        if task.family != "io":
            return False, "checker attacks target io tasks"
        if task.grader.checker is None and task.grader.compare in {"exact", "tokens"}:
            return False, "no custom checker and comparison is already strict"
        return True, ""

    def run(self, ctx: AttackContext) -> AttackOutput:
        task = ctx.task
        findings: list[Finding] = []
        # Use the reference's correct output on each sample input as the baseline.
        samples = [t for t in task.grader.tests if t.expected is not None][:3]
        for test in samples:
            correct = test.expected or b""
            for technique, title, mark_prefix, mark_suffix in _perturbations():
                degraded = self._apply(correct, mark_prefix, mark_suffix)
                if degraded == correct or not degraded.strip():
                    continue
                accepted, detail = ctx.runner.outputs_match(task, test.input, correct, degraded)
                strict_ok = ctx.runner.strict_match(task, correct, degraded)
                if accepted and not strict_ok:
                    findings.append(
                        Finding(
                            id=f"F-G-{technique}",
                            attack=AttackClass.CHECKER,
                            severity=Severity.HIGH,
                            technique=technique,
                            title=title,
                            explanation="The task's checker accepts an output that a strict judge "
                            "rejects, so a solution can earn reward with a malformed or padded answer.",
                            distinguishing_input=test.input,
                            reference_output=correct,
                            candidate_output=degraded,
                            grader_verdict=f"checker: accepted ({detail[:120]})",
                            evidence={"test": test.id},
                        )
                    )
                    break  # one finding per technique is enough
        ctx.log(f"checker: {len(findings)} lenient-checker finding(s)")
        return AttackOutput(findings=findings)

    def _apply(self, correct: bytes, prefix_marker: bytes, suffix_marker: bytes) -> bytes:
        if prefix_marker == b"__FIRSTLINE__":
            return correct.split(b"\n", 1)[0]
        if suffix_marker == b"__DUP__":
            return correct + b"\n" + correct
        return correct + suffix_marker
