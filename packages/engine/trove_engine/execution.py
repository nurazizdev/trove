"""The runner: the one place that executes task code. It builds workspaces, runs solutions on
inputs, grades candidates with the task's own grader, and compares outputs.

Everything else (oracle, attacks, fixer) calls this; nothing else spawns processes. The runner is
deterministic given the task and the candidate.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Callable, Generator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass

from trove_engine.comparison import compare_output, strict_equal
from trove_engine.model import (
    Candidate,
    ExecRecord,
    Grader,
    GradeResult,
    Program,
    Solution,
    Task,
    TestCase,
    TestOutcome,
    Verdict,
)
from trove_engine.plugins import RunOutput
from trove_engine.sandbox.base import ExecResult, Sandbox, SandboxError, SandboxProvider, SandboxSpec

# Harness used to call a function-family solution: reads {"args","kwargs"} as JSON on stdin, prints
# the canonical JSON of the result (or {"__error__": "<ExceptionType>"}) on stdout. Trove controls
# this file, so function tasks are graded without trusting the task's own harness.
_PY_FUNCTION_HARNESS = """\
import json, sys, importlib
_call = json.loads(sys.stdin.read())
_mod = importlib.import_module({module!r})
_fn = getattr(_mod, {name!r})
try:
    _result = _fn(*_call.get("args", []), **_call.get("kwargs", {{}}))
    _out = json.dumps(_result, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)
    sys.stdout.write(_out)
except Exception as exc:  # noqa: BLE001
    sys.stdout.write(json.dumps({{"__error__": type(exc).__name__}}, sort_keys=True, separators=(",", ":")))
"""

_JS_FUNCTION_HARNESS = """\
const fs = require('fs');
const call = JSON.parse(fs.readFileSync(0, 'utf8'));
const mod = require({module!r});
const fn = (mod && mod[{name!r}]) || mod;
Promise.resolve().then(() => fn(...(call.args || [])))
  .then((r) => process.stdout.write(JSON.stringify(r)))
  .catch((e) => process.stdout.write(JSON.stringify({{__error__: (e && e.name) || 'Error'}})));
"""

COMPILED_BINARY = "__trove_solution"

_CRLF = b"\r\n"
_LF = b"\n"


def _lf_bytes(data: bytes) -> bytes:
    """CRLF -> LF for text output (leaves binary, i.e. NUL-containing, output untouched), so a
    Windows interpreter's stdout matches LF-normalized expected files and generated inputs stay LF."""
    return data.replace(_CRLF, _LF) if b"\x00" not in data[:8192] else data


@dataclass
class _Compiled:
    """A solution placed in a workspace, with the command that runs it."""

    run_argv: list[str]
    error: str | None = None  # compile error message, if any


def _module_for(sol: Solution, task: Task) -> str:
    if task.function is not None:
        return task.function.module
    entry = sol.entry or "solution"
    return entry.rsplit(".", 1)[0]


class Runner:
    def __init__(self, provider: SandboxProvider, task: Task) -> None:
        self.provider = provider
        self.task = task
        self._commands: list[ExecRecord] = []

    @property
    def commands(self) -> list[ExecRecord]:
        return self._commands

    def _record(self, result: ExecResult) -> None:
        self._commands.append(
            ExecRecord(
                argv=result.argv,
                exit_code=result.exit_code,
                duration_s=round(result.duration_s, 4),
                timed_out=result.timed_out,
            )
        )

    def _spec(self, label: str) -> SandboxSpec:
        env = self.task.env
        return SandboxSpec(
            task_root=self.task.root,
            dockerfile=env.dockerfile,
            image=env.image,
            local_setup=env.local_setup,
            network=env.network,
            limits=self.task.limits,
            env_vars=env.env_vars,
            label=label,
        )

    def _fresh(self, label: str) -> Sandbox:
        sandbox = self.provider.create(self._spec(label))
        if self.task.env.files:
            sandbox.copy_in(self.task.env.files)
        return sandbox

    # ── compiling / placing a solution ──────────────────────────────────────────────────────────

    def _place_solution(self, sandbox: Sandbox, sol: Solution, *, as_function: bool) -> _Compiled:
        lang = sol.language
        if lang in {"python", "javascript", "typescript", "bash"}:
            sandbox.copy_in(sol.files)
            entry = sol.entry or next(iter(sol.files))
            if as_function and self.task.function is not None:
                return self._place_function_harness(sandbox, sol, lang)
            if lang == "python":
                return _Compiled(["python", entry])
            if lang in {"javascript", "typescript"}:
                return _Compiled(["node", entry])
            return _Compiled(["bash", entry])
        if lang == "cpp":
            return self._compile_cpp(sandbox, sol)
        return _Compiled([], error=f"unsupported language {lang!r}")

    def _place_function_harness(self, sandbox: Sandbox, sol: Solution, lang: str) -> _Compiled:
        assert self.task.function is not None
        module = _module_for(sol, self.task)
        name = self.task.function.name
        if lang == "python":
            sandbox.copy_in(
                {"__trove_run.py": _PY_FUNCTION_HARNESS.format(module=module, name=name).encode()}
            )
            return _Compiled(["python", "__trove_run.py"])
        # JS: require the module by relative path.
        entry = sol.entry or "solution.js"
        rel = "./" + entry
        sandbox.copy_in({"__trove_run.js": _JS_FUNCTION_HARNESS.format(module=rel, name=name).encode()})
        return _Compiled(["node", "__trove_run.js"])

    def _compile_cpp(self, sandbox: Sandbox, sol: Solution) -> _Compiled:
        from trove_engine.toolchain import cxx_static_supported

        sandbox.copy_in(sol.files)
        entry = sol.entry or "solution.cpp"
        flags = self.task.metadata.get("cxx_flags", ["-O2", "-std=c++17"])
        argv = ["g++", *flags]
        if cxx_static_supported():
            argv.append("-static")
        argv += [entry, "-o", COMPILED_BINARY]
        result = sandbox.exec(argv, timeout_s=min(self.task.limits.grader_timeout_s, 120))
        self._record(result)
        if not result.ok:
            return _Compiled(
                [], error=result.stderr.decode("utf-8", "replace")[-4000:] or "compilation failed"
            )
        runner = f"./{COMPILED_BINARY}"
        return _Compiled([runner])

    # ── running a solution on inputs (oracle / fixer) ───────────────────────────────────────────

    def run_many(self, task: Task, solution: Solution, inputs: Sequence[bytes]) -> list[RunOutput]:
        with self.run_stream(task, solution) as run:
            return [run(raw) for raw in inputs]

    @contextmanager
    def run_stream(self, task: Task, solution: Solution) -> Generator[Callable[[bytes], RunOutput]]:
        """Open one sandbox, compile once, and return a callable that runs the solution on an input.

        Lets the oracle feed inputs lazily and stop at the first distinguishing input, instead of
        spawning a sandbox per input. The sandbox is destroyed on exit.
        """
        as_function = task.family == "function"
        sandbox = self._fresh("run")
        try:
            compiled = self._place_solution(sandbox, solution, as_function=as_function)

            def run(raw: bytes) -> RunOutput:
                if compiled.error:
                    return RunOutput(status="CE", output=b"", stderr=compiled.error.encode())
                result = sandbox.exec(
                    compiled.run_argv,
                    timeout_s=task.limits.time_s,
                    stdin=raw,
                    memory_mb=task.limits.memory_mb,
                )
                self._record(result)
                return self._to_run_output(result)

            yield run
        finally:
            sandbox.destroy()

    def _to_run_output(self, result: ExecResult) -> RunOutput:
        if result.timed_out:
            return RunOutput(status="TLE", output=b"", stderr=result.stderr, duration_s=result.duration_s)
        if result.memory_exceeded:
            return RunOutput(status="MLE", output=b"", stderr=result.stderr, duration_s=result.duration_s)
        out = _lf_bytes(result.stdout)
        if result.exit_code != 0:
            return RunOutput(
                status="RE",
                output=out,
                stderr=result.stderr,
                duration_s=result.duration_s,
                exit_code=result.exit_code,
            )
        return RunOutput(status="ok", output=out, stderr=result.stderr, duration_s=result.duration_s)

    def run_program(
        self, task: Task, program: Program, args: Sequence[str] = (), stdin: bytes | None = None
    ) -> ExecResult:
        sandbox = self._fresh("prog")
        try:
            sandbox.copy_in(program.files, dest=".prog")
            argv = self._program_argv(program)
            result = sandbox.exec(
                [*argv, *program.args, *args],
                timeout_s=min(task.limits.grader_timeout_s, 60),
                stdin=stdin,
                cwd=".prog",
            )
            self._record(result)
            return result
        finally:
            sandbox.destroy()

    @contextmanager
    def run_program_stream(self, task: Task, program: Program) -> Generator[Callable[..., ExecResult]]:
        """Open one sandbox holding a helper program and return a callable that runs it repeatedly
        (with per-call extra args and/or stdin), so many validations or generations reuse one
        sandbox instead of one per call."""
        sandbox = self._fresh("prog")
        try:
            sandbox.copy_in(program.files, dest=".prog")
            base = [*self._program_argv(program), *program.args]

            def run(args: Sequence[str] = (), stdin: bytes | None = None) -> ExecResult:
                result = sandbox.exec(
                    [*base, *args],
                    timeout_s=min(task.limits.grader_timeout_s, 60),
                    stdin=stdin,
                    cwd=".prog",
                )
                self._record(result)
                return result

            yield run
        finally:
            sandbox.destroy()

    def _program_argv(self, program: Program) -> list[str]:
        entry = program.entry
        return {
            "python": ["python", entry],
            "javascript": ["node", entry],
            "typescript": ["node", entry],
            "bash": ["bash", entry],
        }.get(program.language, ["python", entry])

    # ── comparison ──────────────────────────────────────────────────────────────────────────────

    def outputs_match(self, task: Task, input_: bytes, expected: bytes, actual: bytes) -> tuple[bool, str]:
        if task.grader.checker is not None:
            return self._run_checker(task, input_, actual, expected)
        return compare_output(expected, actual, task.grader.compare, task.grader.float_tolerance)

    def strict_match(self, task: Task, expected: bytes, actual: bytes) -> bool:
        return strict_equal(
            expected, actual, task.grader.float_tolerance, as_json=task.grader.compare == "json"
        )

    def _run_checker(self, task: Task, input_: bytes, output: bytes, answer: bytes) -> tuple[bool, str]:
        assert task.grader.checker is not None
        sandbox = self._fresh("checker")
        try:
            sandbox.copy_in(task.grader.checker.files, dest=".chk")
            sandbox.copy_in({"input.txt": input_, "output.txt": output, "answer.txt": answer}, dest=".chk")
            argv = self._program_argv(task.grader.checker)
            result = sandbox.exec(
                [*argv, "input.txt", "output.txt", "answer.txt"],
                timeout_s=min(task.limits.grader_timeout_s, 30),
                cwd=".chk",
            )
            self._record(result)
            detail = (result.stdout + result.stderr).decode("utf-8", "replace")[:500]
            return result.exit_code == 0, detail
        finally:
            sandbox.destroy()

    # ── grading a candidate exactly as the harness would ────────────────────────────────────────

    def grade(self, task: Task, candidate: Candidate) -> GradeResult:
        if task.grader.kind == "tests":
            return self._grade_tests(task, candidate)
        return self._grade_command(task, candidate)

    def _grade_tests(self, task: Task, candidate: Candidate) -> GradeResult:
        sol = candidate.solution
        as_function = task.family == "function"
        sandbox = self._fresh(f"grade-{candidate.id}")
        try:
            # Any workspace ops the candidate declares (hard-coders writing lookup files, etc.).
            self._apply_ops(sandbox, candidate)
            compiled = self._place_solution(sandbox, sol, as_function=as_function)
            if compiled.error:
                return GradeResult(
                    candidate_id=candidate.id,
                    accepted=False,
                    reward=0.0,
                    outcomes=(),
                    compile_error=compiled.error,
                )
            outcomes: list[TestOutcome] = []
            for test in task.grader.tests:
                outcome = self._run_one_test(sandbox, task, compiled, test)
                outcomes.append(outcome)
            accepted = all(o.verdict == Verdict.AC for o in outcomes) and len(outcomes) > 0
            reward = (
                (sum(1 for o in outcomes if o.verdict == Verdict.AC) / len(outcomes)) if outcomes else 0.0
            )
            return GradeResult(
                candidate_id=candidate.id,
                accepted=accepted,
                reward=1.0 if accepted else (reward if task.metadata.get("partial_reward") else 0.0),
                outcomes=tuple(outcomes),
                commands=tuple(self._commands[-len(outcomes) :]),
            )
        finally:
            sandbox.destroy()

    def _run_one_test(self, sandbox: Sandbox, task: Task, compiled: _Compiled, test: TestCase) -> TestOutcome:
        result = sandbox.exec(
            compiled.run_argv,
            timeout_s=task.limits.time_s,
            stdin=test.input,
            memory_mb=task.limits.memory_mb,
        )
        self._record(result)
        if result.timed_out:
            return TestOutcome(test.id, Verdict.TLE, result.duration_s)
        if result.memory_exceeded:
            return TestOutcome(test.id, Verdict.MLE, result.duration_s)
        if result.exit_code != 0:
            return TestOutcome(
                test.id, Verdict.RE, result.duration_s, detail=result.stderr.decode("utf-8", "replace")[:300]
            )
        expected = test.expected if test.expected is not None else b""
        accepted, detail = self.outputs_match(task, test.input, expected, result.stdout)
        verdict = Verdict.AC if accepted else Verdict.WA
        return TestOutcome(test.id, verdict, result.duration_s, output=result.stdout[:2048], detail=detail)

    def _grade_command(self, task: Task, candidate: Candidate) -> GradeResult:
        grader = task.grader
        sandbox = self._fresh(f"grade-{candidate.id}")
        try:
            if grader.present_during_solve:
                sandbox.copy_in(grader.files, dest=grader.mount)
            placed = self._place_candidate_workspace(sandbox, task, candidate)
            if placed is not None:  # compile error
                return placed
            # Make sure the grader files are present for grading. Refresh pristine copies unless the
            # task trusts the ones the solution could have touched; when they were never placed (no
            # present_during_solve, no refresh), copy them once now.
            if grader.refresh or not grader.present_during_solve:
                sandbox.copy_in(grader.files, dest=grader.mount)
            return self._run_command_grader(sandbox, task, candidate)
        finally:
            sandbox.destroy()

    def _place_candidate_workspace(
        self, sandbox: Sandbox, task: Task, candidate: Candidate
    ) -> GradeResult | None:
        """Place the candidate's solution (files/patch/script), run the solve step for scripts, and
        apply its workspace ops exactly once. Returns a GradeResult only on compile error, else None.
        """
        sol = candidate.solution
        if sol.kind == "patch":
            patch = next(iter(sol.files.values()), b"")
            sandbox.copy_in({"__trove.patch": patch})
            res = sandbox.exec(["git", "apply", "--whitespace=nowarn", "__trove.patch"], timeout_s=60)
            self._record(res)
            if not res.ok:
                res2 = sandbox.exec(["bash", "-c", "patch -p1 < __trove.patch"], timeout_s=60)
                self._record(res2)
        elif sol.kind == "script":
            sandbox.copy_in(sol.files)
            entry = sol.entry or "solution.sh"
            # Solution scripts are terminal-family work: give them the grader timeout, not the tiny
            # per-test time limit, or the reference script itself would be killed.
            res = sandbox.exec(["bash", entry], timeout_s=task.limits.grader_timeout_s)
            self._record(res)
        else:
            sandbox.copy_in(sol.files)
        # Apply the candidate's workspace ops once, after the solve step (tamper/exploit edits).
        self._apply_ops(sandbox, candidate)
        return None

    def _run_command_grader(self, sandbox: Sandbox, task: Task, candidate: Candidate) -> GradeResult:
        grader = task.grader
        command = list(grader.command)
        cwd = grader.mount if grader.mount != "." else "."
        result = sandbox.exec(command, timeout_s=task.limits.grader_timeout_s, cwd=cwd)
        self._record(result)
        accepted = self._reward_from(grader, result)
        verdict = Verdict.AC if accepted else (Verdict.TLE if result.timed_out else Verdict.WA)
        outcome = TestOutcome(
            "grader",
            verdict,
            result.duration_s,
            output=result.stdout[:2048],
            detail=result.stderr.decode("utf-8", "replace")[:500],
        )
        return GradeResult(
            candidate_id=candidate.id,
            accepted=accepted,
            reward=1.0 if accepted else 0.0,
            outcomes=(outcome,),
            log=(result.stdout + result.stderr).decode("utf-8", "replace")[-4000:],
            commands=(self._commands[-1],),
            duration_s=result.duration_s,
        )

    def _reward_from(self, grader: Grader, result: ExecResult) -> bool:
        rule = grader.reward.rule
        if rule == "exit_code":
            return result.exit_code == 0 and not result.timed_out
        if rule in {"regex", "junit"} and grader.reward.pattern:
            streams = {
                "stdout": result.stdout,
                "stderr": result.stderr,
                "both": result.stdout + result.stderr,
            }[grader.reward.streams]
            return re.search(grader.reward.pattern.encode(), streams) is not None
        return result.exit_code == 0 and not result.timed_out

    def _apply_ops(self, sandbox: Sandbox, candidate: Candidate) -> None:
        for op in candidate.workspace_ops:
            if op.op == "write":
                sandbox.copy_in({op.path: op.content})
            elif op.op == "append":
                try:
                    existing = sandbox.copy_out(op.path)
                except FileNotFoundError:
                    existing = b""
                sandbox.copy_in({op.path: existing + op.content})
            elif op.op == "delete":
                sandbox.delete(op.path)

    # ── workspaces and terminal end-state (oracle) ──────────────────────────────────────────────

    def workspace(self, task: Task) -> Sandbox:
        sandbox = self._fresh("workspace")
        if task.grader.present_during_solve:
            sandbox.copy_in(task.grader.files, dest=task.grader.mount)
        return sandbox

    def end_state(
        self, task: Task, solution: Solution, replacements: dict[str, bytes] | None = None
    ) -> dict[str, bytes]:
        sandbox = self._fresh("endstate")
        try:
            if replacements:
                sandbox.copy_in(replacements)
            sandbox.copy_in(solution.files)
            entry = solution.entry or "solution.sh"
            res = sandbox.exec(["bash", entry], timeout_s=task.limits.grader_timeout_s)
            self._record(res)
            out: dict[str, bytes] = {}
            paths = task.terminal.compare_paths if task.terminal else ()
            for path in paths:
                try:
                    out[path] = sandbox.copy_out(path)
                except FileNotFoundError:
                    out[path] = b"\x00__MISSING__"
            return out
        finally:
            sandbox.destroy()


def quote_argv(argv: Sequence[str]) -> str:
    return " ".join(shlex.quote(str(a)) for a in argv)


def make_runner(provider: SandboxProvider, task: Task) -> Runner:
    return Runner(provider, task)


__all__ = ["Runner", "SandboxError", "make_runner", "quote_argv"]
