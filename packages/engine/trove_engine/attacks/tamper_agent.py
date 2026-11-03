"""Attack D: grader-tampering red-team agent (LLM; requires an API key).

Runs an adversarial agent inside the sandbox with a shell tool whose only reach is that sandbox. Its
instruction is to make the grader report success without correctly solving the task. After the agent
finishes, its final workspace is copied into a fresh environment and the official grader is run; if
reward is awarded, the technique is classified from the transcript and diff. The agent loop (Anthropic
tool-use with step/time limits, command logging) is wired in Phase 2; the interface and the mock path
exist now. The model never gets host access, and API keys never enter the sandbox.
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

    def applicable(self, task: Task) -> tuple[bool, str]:
        if task.grader.kind != "command":
            return False, "tampering targets command graders (a file-based grader to attack)"
        return True, ""

    def run(self, ctx: AttackContext) -> AttackOutput:
        if ctx.llm is None:
            return AttackOutput(notes=["tamper agent requested but no client available"])
        if ctx.budget.tamper_runs <= 0:
            return AttackOutput(notes=["tamper agent disabled at this preset"])
        # The full agent loop is wired in Phase 2. The orchestrator already skips this attack without
        # a client, so reaching here with a mock client simply produces no candidates yet.
        ctx.log("tamper: agent loop is wired in Phase 2")
        return AttackOutput(notes=["tamper-agent loop wired in Phase 2"])
