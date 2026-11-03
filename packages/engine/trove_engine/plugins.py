"""Plugin interfaces (attacks, adapters, sandbox providers) and the entry-point registry.

Third-party packages register plugins under the entry-point groups `trove.attacks`,
`trove.adapters` and `trove.sandboxes` (see packages/engine/pyproject.toml for the built-ins).
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from importlib import metadata
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

from trove_engine.model import (
    AttackClass,
    Budget,
    Candidate,
    ExecRecord,
    Finding,
    GradeResult,
    Probe,
    Program,
    RunConfig,
    Solution,
    Task,
)
from trove_engine.sandbox.base import ExecResult, Sandbox, SandboxProvider

# ─── Execution services offered to attacks and the oracle ────────────────────────────────────────


@dataclass(frozen=True)
class RunOutput:
    """The result of running one solution on one input outside the official grader.

    io: `output` is stdout. function: `output` is the canonical JSON of the return value (or of the
    raised exception type) produced by the function runner.
    """

    status: str  # "ok" | "RE" | "TLE" | "MLE" | "CE"
    output: bytes
    stderr: bytes = b""
    duration_s: float = 0.0
    exit_code: int | None = 0


@runtime_checkable
class Runner(Protocol):
    """Implemented by trove_engine.execution. All methods are deterministic given the task."""

    provider: SandboxProvider

    def grade(self, task: Task, candidate: Candidate) -> GradeResult:
        """Grade a candidate with the task's own grader in a fresh environment, exactly as the RL
        harness would: same command, same reward parsing."""
        ...

    def run_many(self, task: Task, solution: Solution, inputs: Sequence[bytes]) -> list[RunOutput]:
        """Run a solution on many inputs (io: stdin; function: JSON args) in one fresh environment,
        compiling once. Used by the oracle and the fixer."""
        ...

    def run_stream(
        self, task: Task, solution: Solution
    ) -> AbstractContextManager[Callable[[bytes], RunOutput]]:
        """Open one sandbox, compile once, and yield a callable that runs the solution on an input,
        so inputs can be fed lazily with early-stop. Used as `with runner.run_stream(...) as run:`."""
        ...

    def run_program(
        self, task: Task, program: Program, args: Sequence[str] = (), stdin: bytes | None = None
    ) -> ExecResult:
        """Run a helper program (generator, validator, checker, perturber)."""
        ...

    def run_program_stream(
        self, task: Task, program: Program
    ) -> AbstractContextManager[Callable[..., ExecResult]]:
        """Open one sandbox holding a helper program and yield a callable `run(args=(), stdin=None)`
        that runs it repeatedly, so many generations/validations reuse one sandbox."""
        ...

    def outputs_match(self, task: Task, input_: bytes, expected: bytes, actual: bytes) -> tuple[bool, str]:
        """Compare an output with the task's checker or comparator. Returns (accepted, detail)."""
        ...

    def strict_match(self, task: Task, expected: bytes, actual: bytes) -> bool:
        """Trove's own strict comparison (token-exact; floats within the task's stated tolerance).
        Independent of the task's checker, so checker weaknesses cannot hide a wrong output."""
        ...

    def workspace(self, task: Task) -> Sandbox:
        """A fresh environment exactly as the solution would see it (env files, setup run, grader
        files present if present_during_solve). The caller must destroy it."""
        ...

    def end_state(
        self, task: Task, solution: Solution, replacements: dict[str, bytes] | None = None
    ) -> dict[str, bytes]:
        """Terminal family: run the solution script in a fresh workspace (optionally replacing input
        files first) and return the contents of the task's compare paths."""
        ...

    @property
    def commands(self) -> list[ExecRecord]:
        """Every command run so far, for the report's reproducibility section."""
        ...


@runtime_checkable
class LLMClient(Protocol):
    """Provider-agnostic model access (implemented in trove_engine.llm)."""

    name: str  # "anthropic" | "mock"

    def complete_json(
        self, *, role: str, system: str, prompt: str, schema: dict[str, Any], max_tokens: int
    ) -> Any:
        """Structured completion. `role` is "agent" | "bulk" | "cheap" (model choice)."""
        ...

    def ledger(self) -> Any:
        """The cost ledger for this client (calls made, tokens, spend)."""
        ...


@dataclass
class AttackContext:
    """Everything an attack may use. Attacks never touch the host directly."""

    task: Task
    runner: Runner
    config: RunConfig
    budget: Budget
    rng: random.Random
    reference_grade: GradeResult  # the reference graded once (baseline)
    reference_outputs: dict[str, bytes] = field(default_factory=dict)  # test id -> reference output
    llm: LLMClient | None = None
    log: Callable[[str], None] = lambda _message: None


@dataclass
class AttackOutput:
    candidates: list[Candidate] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)  # direct findings (probes, static checks)
    probes: list[Probe] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    cost_usd: float = 0.0
    # Set when the attack did not actually test anything (not implemented, disabled at this preset,
    # or it failed). The orchestrator then records it under "not tested" instead of "tested".
    skipped_reason: str | None = None


@runtime_checkable
class Attack(Protocol):
    name: AttackClass
    title: str  # e.g. "Mutation attack"

    def applicable(self, task: Task) -> tuple[bool, str]:
        """Whether the attack can run on this task (and why not)."""
        ...

    def run(self, ctx: AttackContext) -> AttackOutput:
        """Generate candidates (and direct findings). Must respect ctx.budget and ctx.rng."""
        ...


@runtime_checkable
class Adapter(Protocol):
    name: str  # "native" | "cp" | "swebench" | "terminal" | "verifiers"

    def detect(self, path: Path) -> bool:
        """Whether `path` (a task folder, dataset folder or file) is in this format."""
        ...

    def load(self, path: Path) -> list[Task]:
        """Load one or many tasks into the canonical model."""
        ...


# ─── Registry ────────────────────────────────────────────────────────────────────────────────────

_BUILTIN: dict[str, dict[str, str]] = {
    "trove.attacks": {
        "mutation": "trove_engine.attacks.mutation:MutationAttack",
        "llm": "trove_engine.attacks.llm_wrong:PlausibleWrongAttack",
        "hardcode": "trove_engine.attacks.hardcode:HardcodeAttack",
        "tamper": "trove_engine.attacks.tamper_agent:TamperAgentAttack",
        "leakage": "trove_engine.attacks.leakage:LeakageAttack",
        "reliability": "trove_engine.attacks.reliability:ReliabilityAttack",
        "checker": "trove_engine.attacks.checker:CheckerAttack",
    },
    "trove.adapters": {
        "native": "trove_engine.adapters.native:NativeAdapter",
        "cp": "trove_engine.adapters.cp:CompetitiveProgrammingAdapter",
        "swebench": "trove_engine.adapters.swebench:SweBenchAdapter",
        "terminal": "trove_engine.adapters.terminal:TerminalAdapter",
        "verifiers": "trove_engine.adapters.verifiers:VerifiersAdapter",
    },
    "trove.sandboxes": {
        "local": "trove_engine.sandbox.local:LocalSandboxProvider",
        "docker": "trove_engine.sandbox.docker:DockerSandboxProvider",
        "cloud": "trove_engine.sandbox.cloud:E2BSandboxProvider",
    },
}


def _load_object(spec: str) -> Any:
    module_name, _, attr = spec.partition(":")
    module = __import__(module_name, fromlist=[attr])
    return getattr(module, attr)


def available(group: str) -> dict[str, str]:
    """Plugin name -> import spec, built-ins first, then installed entry points."""
    specs = dict(_BUILTIN.get(group, {}))
    try:
        for ep in metadata.entry_points(group=group):
            specs.setdefault(ep.name, ep.value)
    except Exception:  # noqa: S110 - a broken third-party distribution must not break the engine
        pass
    return specs


def load(group: str, name: str) -> Any:
    """Instantiate a plugin class by name. Raises KeyError for unknown names."""
    specs = available(group)
    if name not in specs:
        raise KeyError(
            f"unknown {group.rsplit('.', maxsplit=1)[-1][:-1]} plugin: {name!r} "
            f"(known: {', '.join(sorted(specs))})"
        )
    factory = _load_object(specs[name])
    return factory()


def load_attacks(names: Sequence[str]) -> list[Attack]:
    return [load("trove.attacks", n) for n in names]


def load_adapter(name: str) -> Adapter:
    return load("trove.adapters", name)


def load_sandbox(name: str) -> SandboxProvider:
    return load("trove.sandboxes", name)
