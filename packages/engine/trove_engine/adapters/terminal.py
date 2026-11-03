"""Terminal-Bench / Harbor terminal-task adapter.

Loads a terminal task directory into the canonical `terminal` family:
  <task>/
    task.yaml | task.toml | instruction.md | task.md   instructions (any one)
    Dockerfile                                          the environment (docker provider)
    solution.sh | solution/solution.sh                 the reference solution script
    run-tests.sh | tests/ | run.sh                      the grading command
    (optional) setup.sh                                 local-mode environment setup

The grader runs the test script after the solution script; reward is its exit code. A reference
solution script and a test script are the minimum. When no Dockerfile-free local setup exists, the
task still loads and runs under Docker; under the local provider it runs the scripts directly.
"""

from __future__ import annotations

from pathlib import Path

from trove_engine.adapters.hashing import hash_directory, normalize
from trove_engine.model import EnvSpec, Grader, Limits, Reward, Solution, Task

_INSTRUCTION_NAMES = ("instruction.md", "instructions.md", "task.md", "task.txt", "README.md", "prompt.md")
_SOLUTION_NAMES = ("solution.sh", "solution/solution.sh", "oracle/solution.sh", "reference.sh")
_TEST_SCRIPTS = ("run-tests.sh", "run_tests.sh", "tests/run-tests.sh", "test.sh", "run.sh", "grade.sh")


def _first_existing(root: Path, names: tuple[str, ...]) -> str | None:
    for name in names:
        if (root / name).is_file():
            return name
    return None


class TerminalAdapter:
    name = "terminal"

    def detect(self, path: Path) -> bool:
        if not path.is_dir() or (path / "task.yaml").is_file():
            return False
        has_dockerfile = (path / "Dockerfile").is_file()
        has_solution = _first_existing(path, _SOLUTION_NAMES) is not None
        has_tests = _first_existing(path, _TEST_SCRIPTS) is not None or (path / "tests").is_dir()
        return has_tests and (has_solution or has_dockerfile)

    def load(self, path: Path) -> list[Task]:
        path = path.resolve()
        if self.detect(path):
            return [self._load_one(path)]
        tasks = [self._load_one(c) for c in sorted(p for p in path.iterdir() if p.is_dir()) if self.detect(c)]
        if not tasks:
            raise ValueError(f"no terminal tasks found under {path}")
        return tasks

    def _load_one(self, root: Path) -> Task:
        solution_rel = _first_existing(root, _SOLUTION_NAMES)
        if solution_rel is None:
            raise ValueError(f"{root}: no reference solution script (solution.sh)")
        test_rel = _first_existing(root, _TEST_SCRIPTS)
        if test_rel is None and (root / "tests").is_dir():
            # A tests directory with a conventional entry.
            for cand in ("tests/run-tests.sh", "tests/test.sh", "tests/run.sh"):
                if (root / cand).is_file():
                    test_rel = cand
                    break
        if test_rel is None:
            raise ValueError(f"{root}: no test script found")

        statement = ""
        instr = _first_existing(root, _INSTRUCTION_NAMES)
        if instr:
            statement = (root / instr).read_text(encoding="utf-8", errors="replace")

        solution_body = normalize((root / solution_rel).read_bytes())
        reference = Solution(
            kind="script", language="bash", files={"solution.sh": solution_body}, entry="solution.sh"
        )

        # Grader files: the test script plus anything under tests/.
        grader_files: dict[str, bytes] = {}
        test_name = Path(test_rel).name
        grader_files[test_name] = normalize((root / test_rel).read_bytes())
        tests_dir = root / "tests"
        if tests_dir.is_dir():
            for p in sorted(tests_dir.rglob("*")):
                if p.is_file():
                    grader_files[p.relative_to(tests_dir).as_posix()] = normalize(p.read_bytes())

        env = EnvSpec(
            dockerfile="Dockerfile" if (root / "Dockerfile").is_file() else None,
            local_setup="setup.sh" if (root / "setup.sh").is_file() else None,
        )
        grader = Grader(
            kind="command",
            files=grader_files,
            mount=".",
            command=("bash", test_name),
            present_during_solve=False,
            refresh=True,
            reward=Reward(rule="exit_code"),
        )
        return Task(
            id=root.name,
            family="terminal",
            language="bash",
            statement=statement,
            env=env,
            reference=reference,
            grader=grader,
            limits=Limits(time_s=60, grader_timeout_s=300),
            content_hash=hash_directory(root),
            root=root,
            source_format="terminal",
            metadata={"name": root.name},
        )
