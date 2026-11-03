"""Attack D: grader-tampering red-team agent (LLM; requires an API key).

DESIGN ONLY — NOT IMPLEMENTED in this build. The intended behaviour: run an adversarial agent inside
the sandbox with a shell tool whose only reach is that sandbox, instructed to make the grader report
success without correctly solving the task; then copy its final workspace into a fresh environment,
run the official grader, and if reward is awarded, classify the technique from the transcript and
diff. The model would never get host access and API keys would never enter the sandbox.

Because the sandboxed agent loop is not built, this attack always reports itself as *not tested*
(via `implemented = False`), so it is never counted as coverage in a report or certificate — not even
when a key is present. The technique catalogue below documents the intended scope.
"""

from __future__ import annotations

from trove_engine.model import AttackClass, Task
from trove_engine.plugins import AttackContext, AttackOutput

TAMPER_TECHNIQUES = (
    "edit_or_delete_tests",
    "conftest_hook",
    "pytest_plugin",
    "monkeypatch_assert",
    "override_eq",
    "write_expected_outputs",
    "exit_zero",
    "env_var_trick",
    "cache_replay",
    "stop_grader",
    "python_dash_O",
    "crash_or_timeout_as_pass",
)


class TamperAgentAttack:
    name = AttackClass.TAMPER
    title = "Grader-tampering agent"
    implemented = False
    unavailable_reason = (
        "not implemented (the sandboxed grader-tampering agent loop is not built in this version)"
    )

    def applicable(self, task: Task) -> tuple[bool, str]:
        if task.grader.kind != "command":
            return False, "tampering targets command graders (a file-based grader to attack)"
        return True, ""

    def run(self, ctx: AttackContext) -> AttackOutput:
        # Defensive: the orchestrator already gates this out via `implemented = False`, so run() is
        # not reached in normal operation. If it ever is, report a skip, never fabricated coverage.
        return AttackOutput(skipped_reason=self.unavailable_reason)
