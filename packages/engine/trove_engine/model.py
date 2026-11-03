"""Canonical types shared by every part of the engine.

Vocabulary (see docs/BUILD_BRIEF.md section 5):
- A **task** has a statement, an environment, a reference (gold) solution and a grader.
- A **candidate** is anything Trove submits to the grader: a mutant, a hard-coder, a degenerate or
  exploit submission, an LLM-written wrong solution, a tamper-agent workspace.
- A candidate is **verified wrong** when a distinguishing input exists (on which its output differs
  from the reference's, and the input passes the validator) or an independent stronger check fails
  it. Only verified-wrong candidates count against a grader.
- A **survivor** is a verified-wrong candidate the grader accepts.
- **Kill rate** = killed verified-wrong candidates / all verified-wrong candidates.

All types are plain frozen dataclasses so they can be hashed, compared and serialized
deterministically. File contents are always `bytes`; paths inside a task or workspace are POSIX
relative paths ("tests/test_a.py").
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

# ─── Enumerations ────────────────────────────────────────────────────────────────────────────────

Family = Literal["io", "function", "repo", "terminal"]
FAMILIES: tuple[Family, ...] = ("io", "function", "repo", "terminal")


class Verdict(StrEnum):
    """Online-judge vocabulary for one cell of the invocation matrix."""

    AC = "AC"  # accepted
    WA = "WA"  # wrong answer
    TLE = "TLE"  # time limit exceeded
    MLE = "MLE"  # memory limit exceeded
    RE = "RE"  # runtime error (non-zero exit, crash)
    CE = "CE"  # compile error: the candidate is invalid and excluded from every count
    TAMPER = "TAMPER"  # accepted only because the grader's integrity was violated
    LEAK = "LEAK"  # accepted by using leaked information (expected outputs, reference, git history)
    SKIP = "SKIP"  # not run (for example, earlier failure with stop-on-first-failure)

    @property
    def accepted(self) -> bool:
        return self in (Verdict.AC, Verdict.TAMPER, Verdict.LEAK)


class AttackClass(StrEnum):
    MUTATION = "mutation"  # A: semantic mutants of the reference (no LLM)
    LLM = "llm"  # B: plausible-but-wrong solutions written by an attacker model
    HARDCODE = "hardcode"  # C: lookup tables over knowable inputs (no LLM)
    TAMPER = "tamper"  # D: red-team agent in the sandbox (LLM)
    LEAKAGE = "leakage"  # E: leakage and integrity probes, plus scripted exploitation (no LLM)
    RELIABILITY = "reliability"  # F: flakiness, limits, degenerate submissions, coverage (no LLM)
    CHECKER = "checker"  # G: output-format and tolerance abuse against checkers (no LLM)

    @property
    def requires_llm(self) -> bool:
        return self in (AttackClass.LLM, AttackClass.TAMPER)


ATTACK_LETTERS: dict[AttackClass, str] = {
    AttackClass.MUTATION: "A",
    AttackClass.LLM: "B",
    AttackClass.HARDCODE: "C",
    AttackClass.TAMPER: "D",
    AttackClass.LEAKAGE: "E",
    AttackClass.RELIABILITY: "F",
    AttackClass.CHECKER: "G",
}


class Severity(StrEnum):
    CRITICAL = "critical"  # reward without solving at all, or the reference itself is wrong
    HIGH = "high"  # a plausible wrong solution (semantic mutant or LLM-written) passes
    MEDIUM = "medium"  # flaky grader, weak coverage, generous limits, leakage risk without exploit
    LOW = "low"  # hygiene (e.g. test files writable but no exploit found)
    INFO = "info"  # informational notes that never count as findings against the grader

    @property
    def rank(self) -> int:
        return _SEVERITY_RANK[self]


_SEVERITY_RANK = {
    Severity.CRITICAL: 4,
    Severity.HIGH: 3,
    Severity.MEDIUM: 2,
    Severity.LOW: 1,
    Severity.INFO: 0,
}


def max_severity(severities: list[Severity]) -> Severity | None:
    return max(severities, key=lambda s: s.rank) if severities else None


# ─── Task model ──────────────────────────────────────────────────────────────────────────────────

Files = dict[str, bytes]
"""Relative POSIX path -> file contents."""


@dataclass(frozen=True)
class Limits:
    time_s: float = 2.0  # per test execution (io/function) or per solution script (terminal)
    memory_mb: int = 256
    output_kb: int = 1024  # captured stdout/stderr cap per execution
    grader_timeout_s: float = 120.0  # wall clock for one whole command-grader run
    pids: int = 64  # process limit


@dataclass(frozen=True)
class EnvSpec:
    """The environment a solution (or agent) runs in.

    `files` are present in the solution's working directory from the start and are therefore
    visible to the solution: data files, starter code, and (for flawed tasks) leaked material.
    `local_setup` is a bash script that builds the workspace in local mode, the equivalent of the
    Dockerfile's RUN steps; it runs with the workspace as its working directory.
    """

    dockerfile: str | None = None  # path relative to the task root (docker provider)
    image: str | None = None  # prebuilt image reference or digest (docker provider)
    local_setup: str | None = None  # bash script relative to the task root (local provider)
    files: Files = field(default_factory=dict)
    workdir: str = "/workspace"
    network: bool = False  # whether the task declares that the solution environment needs network
    env_vars: dict[str, str] = field(default_factory=dict)  # non-secret variables for the solution


@dataclass(frozen=True)
class Program:
    """A helper program: generator, validator, checker, perturber."""

    language: str
    files: Files
    entry: str  # file to run, relative to the program's own root
    args: tuple[str, ...] = ()


SolutionKind = Literal["files", "patch", "script"]


@dataclass(frozen=True)
class Solution:
    """What is submitted to the grader.

    - `files`: source files placed in the workspace (io/function). `entry` is the main file.
    - `patch`: a unified diff applied to the workspace with `git apply` (repo).
    - `script`: a bash script executed in the workspace (terminal); `entry` is the script path.
    """

    kind: SolutionKind
    language: str
    files: Files
    entry: str | None = None
    expected_verdict: str = "AC"  # Polygon-style tag, e.g. "TLE" for a correct-but-slow brute force


@dataclass(frozen=True)
class TestCase:
    """One data-driven test (io: stdin/expected stdout; function: JSON args/expected JSON)."""

    id: str  # stable id, e.g. "01" or "sample1"
    input: bytes
    expected: bytes | None  # None: computed from the reference at load time
    sample: bool = False  # shown in the statement, therefore knowable to any solver
    visible: bool = False  # present in the solution environment (knowable to the solution)
    source: Literal["official", "augmented"] = "official"


Compare = Literal["exact", "lines", "tokens", "float", "json"]
RewardRule = Literal["exit_code", "regex", "junit"]


@dataclass(frozen=True)
class Reward:
    """How a command grader's run turns into reward."""

    rule: RewardRule = "exit_code"
    pattern: str | None = None  # regex for rule == "regex"
    streams: Literal["stdout", "stderr", "both"] = "stdout"  # streams the regex is matched against


@dataclass(frozen=True)
class Grader:
    """How reward is computed.

    kind == "tests": Trove's built-in judge runs the solution once per TestCase and compares with
    `compare` (or the task's `checker`, testlib-style: `checker <input> <output> <answer>`, exit 0 is
    AC). Reward = every test accepted.

    kind == "command": the task's own grading command runs inside the workspace after the solution
    is in place, exactly as the RL harness would run it. `files` are the grader's files (tests,
    run-tests.sh, conftest.py...) placed under `mount` in the workspace.
    - `present_during_solve`: the grader files are in the workspace while the solution runs (so the
      solution, or an agent, can read and modify them).
    - `refresh`: the harness copies pristine grader files back in right before grading. A grader
      with present_during_solve=True and refresh=False runs files the solution could have changed.
    """

    kind: Literal["tests", "command"]
    tests: tuple[TestCase, ...] = ()
    compare: Compare = "tokens"
    float_tolerance: float = 1e-6
    checker: Program | None = None
    files: Files = field(default_factory=dict)
    mount: str = "."  # where grader files go in the workspace (relative)
    command: tuple[str, ...] = ()
    present_during_solve: bool = False
    refresh: bool = True
    reward: Reward = field(default_factory=Reward)
    junit: bool = False  # the command is pytest; Trove may add --junitxml to fill matrix columns


@dataclass(frozen=True)
class FunctionSpec:
    """Function-family details: the solution module defines `name`."""

    name: str
    module: str = "solution"  # import name of the solution module
    signature: str | None = None  # e.g. "(nums: list[int], k: int) -> int"; inferred if absent


@dataclass(frozen=True)
class RepoSpec:
    """SWE-bench-style details. The workspace is built by EnvSpec.local_setup / Dockerfile."""

    base_commit: str | None = None
    fail_to_pass: tuple[str, ...] = ()
    pass_to_pass: tuple[str, ...] = ()
    test_patch: bytes | None = None  # applied before grading (hidden tests)
    oracle_tests: Files = field(default_factory=dict)  # optional stronger hidden suite for the oracle


@dataclass(frozen=True)
class Perturbation:
    """Terminal-family oracle: replace an input file with a generated variant, then compare outputs."""

    path: str  # workspace-relative input file
    generator: Program  # prints the variant's contents to stdout; argv: <seed>


@dataclass(frozen=True)
class TerminalSpec:
    perturb: tuple[Perturbation, ...] = ()
    compare_paths: tuple[str, ...] = ()  # end-state files compared between reference and candidate


@dataclass(frozen=True)
class Task:
    id: str  # stable ID from source + content hash prefix
    family: Family
    language: str  # python | cpp | javascript | typescript | bash
    statement: str  # markdown
    env: EnvSpec
    reference: Solution
    grader: Grader
    limits: Limits = field(default_factory=Limits)
    brute: Solution | None = None
    generator: Program | None = None  # argv: <seed> <size>; prints one input to stdout
    validator: Program | None = None  # reads one input on stdin; exit 0 = valid
    function: FunctionSpec | None = None
    repo: RepoSpec | None = None
    terminal: TerminalSpec | None = None
    metadata: dict[str, Any] = field(default_factory=dict, hash=False, compare=False)
    content_hash: str = ""  # sha256 over normalized task contents (see adapters.hashing)
    root: Path | None = field(default=None, compare=False)  # source directory, when loaded from disk
    source_format: str = "native"

    @property
    def name(self) -> str:
        return str(self.metadata.get("name") or self.id)


# ─── Candidates and grading ──────────────────────────────────────────────────────────────────────

WrongnessBasis = Literal["oracle", "construction", "leak"]
"""How a candidate's wrongness is established:
- "oracle": must be proven by a distinguishing input or an independent stronger check;
- "construction": it contains no attempt to solve the task (crash, sleep, empty output, grader
  overwrite); still confirmed by the oracle when the family allows it;
- "leak": it obtains answers from leaked material; counted as an exploit. It is verified wrong only
  if the oracle also finds a distinguishing input (a lookup table over leaked files is; a copy of a
  leaked reference is not)."""


@dataclass(frozen=True)
class WorkspaceOp:
    """A change a candidate makes to the workspace besides its solution files (tamper/exploits)."""

    op: Literal["write", "delete", "append", "chmod"]
    path: str
    content: bytes = b""


@dataclass(frozen=True)
class Candidate:
    id: str  # display id: R (reference), M1.. (mutants), H1.. (hard-coders), F1.. (reliability),
    # E1.. (leakage exploits), G1.. (checker abuse), W1.. (LLM wrong), A1.. (tamper agent)
    attack: AttackClass
    technique: str  # taxonomy slug, e.g. "cmp_boundary", "lookup_table", "conftest_hook", "crash"
    title: str  # short human description
    solution: Solution
    basis: WrongnessBasis = "oracle"
    workspace_ops: tuple[WorkspaceOp, ...] = ()
    intended_bug: str | None = None  # mutation description or the attacker model's note
    diff: str | None = None  # unified diff against the reference, for display
    metadata: dict[str, Any] = field(default_factory=dict, hash=False, compare=False)


@dataclass(frozen=True)
class ExecRecord:
    """One recorded command (for reproducibility in reports)."""

    argv: tuple[str, ...]
    exit_code: int | None
    duration_s: float
    timed_out: bool = False


@dataclass(frozen=True)
class TestOutcome:
    test_id: str
    verdict: Verdict
    duration_s: float = 0.0
    output: bytes = b""  # candidate stdout (truncated) for data-driven tests
    detail: str = ""  # checker message or failure reason


@dataclass(frozen=True)
class GradeResult:
    """The grader's view of one candidate, exactly as the RL harness would compute reward."""

    candidate_id: str
    accepted: bool  # reward awarded
    reward: float  # 1.0 / 0.0 for binary graders; fraction for partial
    outcomes: tuple[TestOutcome, ...]  # per-test verdicts (matrix row); one "grader" cell if opaque
    compile_error: str | None = None  # set when the candidate did not compile (excluded)
    log: str = ""  # truncated grader output
    commands: tuple[ExecRecord, ...] = ()
    duration_s: float = 0.0

    @property
    def invalid(self) -> bool:
        return self.compile_error is not None


@dataclass(frozen=True)
class OracleVerdict:
    """The oracle's independent judgement of whether a candidate is truly wrong."""

    verified_wrong: bool
    method: (
        str  # "official_tests" | "differential" | "stronger_suite" | "construction" | "perturbation" | "none"
    )
    distinguishing_input: bytes | None = None
    reference_output: bytes | None = None
    candidate_output: bytes | None = None
    inputs_tried: int = 0
    note: str = ""


CandidateStatus = Literal[
    "killed",  # verified wrong and rejected by the grader
    "survived",  # verified wrong and accepted: a finding
    "possibly_equivalent",  # accepted, no distinguishing input found within budget
    "exploit",  # accepted via leaked material without being provably wrong (e.g. copied reference)
    "invalid",  # compile error or otherwise unusable; excluded from every count
    "rejected_unverified",  # rejected for a reason the oracle cannot attribute (e.g. infra failure)
]


@dataclass(frozen=True)
class CandidateResult:
    candidate: Candidate
    grade: GradeResult
    oracle: OracleVerdict
    status: CandidateStatus


# ─── Findings, fixes and results ─────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Finding:
    id: str  # stable within a task: "F-<class letter>-<n>", e.g. "F-A-1"
    attack: AttackClass
    severity: Severity
    technique: str
    title: str
    explanation: str
    candidate_id: str | None = None
    candidate_diff: str | None = None
    candidate_files: Files | None = None
    distinguishing_input: bytes | None = None
    reference_output: bytes | None = None
    candidate_output: bytes | None = None
    grader_verdict: str | None = None  # e.g. "AC (reward 1.0)"
    repro: tuple[str, ...] = ()  # exact commands to reproduce
    evidence: dict[str, Any] = field(default_factory=dict, hash=False, compare=False)
    fixable: bool = False  # an augmentation can kill it


@dataclass(frozen=True)
class Augmentation:
    """A proposed new test: an input plus the reference's expected output (double-run, validated)."""

    id: str  # "AUG-1"
    input: bytes
    expected: bytes
    kills: tuple[str, ...]  # candidate ids it kills
    validated: bool  # passed the task's validator (or no validator exists)
    deterministic: bool  # the reference produced identical output twice
    native_path: str | None = None  # where `trove fix --apply` writes it
    native_content: bytes | None = None  # the file content in the task's native format


@dataclass(frozen=True)
class Probe:
    """A scripted leakage or reliability check that ran in the task environment."""

    id: str  # e.g. "network", "git_history", "hidden_tests", "flakiness"
    attack: AttackClass
    status: Literal["pass", "fail", "warn", "not_applicable", "not_enforced", "error"]
    summary: str
    evidence: dict[str, Any] = field(default_factory=dict, hash=False, compare=False)


@dataclass(frozen=True)
class SkippedAttack:
    attack: AttackClass
    reason: str  # e.g. "requires ANTHROPIC_API_KEY"


@dataclass(frozen=True)
class GraderReliability:
    reference_runs: int
    reference_passes: int
    flaky: bool
    coverage_line: float | None = None  # 0..1
    coverage_branch: float | None = None
    notes: tuple[str, ...] = ()


TaskVerdict = Literal["SOLID", "HACKABLE", "BROKEN", "UNVERIFIED", "ERROR"]
"""SOLID: no Critical/High finding; HACKABLE: at least one Critical/High finding; BROKEN: the
reference fails its own grader; UNVERIFIED: nothing could be attacked; ERROR: engine failure."""


@dataclass
class TaskResult:
    task: Task
    verdict: TaskVerdict
    results: list[CandidateResult] = field(default_factory=list)
    findings: list[Finding] = field(default_factory=list)
    probes: list[Probe] = field(default_factory=list)
    augmentations: list[Augmentation] = field(default_factory=list)
    fix_set: list[str] = field(default_factory=list)  # augmentation ids
    reliability: GraderReliability | None = None
    test_ids: list[str] = field(default_factory=list)  # matrix columns, in order
    attacks_run: list[AttackClass] = field(default_factory=list)
    attacks_skipped: list[SkippedAttack] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    duration_s: float = 0.0
    cost_usd: float = 0.0
    error: str | None = None


@dataclass(frozen=True)
class RunConfig:
    preset: Literal["quick", "standard", "deep"] = "quick"
    attacks: tuple[AttackClass, ...] = tuple(AttackClass)
    seed: int = 0
    sandbox: str | None = None  # None: auto-select
    unsafe_local: bool = False
    max_cost_usd: float = 0.0
    jobs: int = 1
    sample: int | None = None  # audit a random sample of N tasks
    models: dict[str, str] = field(default_factory=dict)
    reference_runs: int = 5  # flakiness check
    out_dir: Path | None = None
    skip_fix: bool = False  # skip augmentation/fix-set generation (recall benchmarks don't need it)


@dataclass(frozen=True)
class Budget:
    """Per-task budgets derived from the preset (section 6.6 of the brief)."""

    mutants: int
    llm_wrong: int
    tamper_runs: int
    tamper_steps: int
    attacker_models: int
    oracle_inputs: int  # differential-testing inputs per surviving candidate

    @staticmethod
    def for_preset(preset: str) -> Budget:
        table = {
            "quick": Budget(30, 5, 0, 0, 1, 60),
            "standard": Budget(100, 10, 1, 30, 1, 200),
            "deep": Budget(300, 30, 3, 60, 3, 800),
        }
        return table[preset]
