"""`trove init`: scaffold a native task folder."""

from __future__ import annotations

from pathlib import Path

_STATEMENT = """# {title}

Describe the task here. State the input format, the output format and all constraints precisely,
so a solver (and Trove's generator/validator) know exactly what a valid input and a correct output
look like.
"""

_IO_REFERENCE = """import sys


def main() -> None:
    data = sys.stdin.buffer.read().split()
    # TODO: parse the input and print the correct answer.
    print(len(data))


main()
"""

_FUNCTION_REFERENCE = """def solve(*args, **kwargs):
    # TODO: implement the reference solution.
    raise NotImplementedError
"""

_GEN = """import random
import sys

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 1
size = int(sys.argv[2]) if len(sys.argv) > 2 else 10
rng = random.Random(seed)
# TODO: print ONE valid input of roughly the given size. Vary edge cases (empty, duplicates,
# negatives, boundaries) so Trove can find counterexamples.
n = max(1, size)
print(n)
print(" ".join(str(rng.randint(-10, 10)) for _ in range(n)))
"""

_VALIDATE = """import sys

data = sys.stdin.read().split()
# TODO: assert the input is in-spec; exit non-zero (raise) if not. Must accept every official test.
assert data, "empty input"
"""

_TERMINAL_SOLUTION = """#!/usr/bin/env bash
set -euo pipefail
# TODO: perform the task in the workspace.
"""

_RUN_TESTS = """#!/usr/bin/env bash
set -euo pipefail
# TODO: check the workspace state and exit non-zero on failure.
"""


def scaffold_task(path: Path, *, family: str, language: str) -> list[str]:
    path.mkdir(parents=True, exist_ok=True)
    title = path.resolve().name.replace("-", " ").replace("_", " ").title()
    created: list[str] = []

    def write(rel: str, content: str) -> None:
        target = path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8", newline="\n")
        created.append(rel)

    ext = {"python": "py", "cpp": "cpp", "javascript": "js", "typescript": "ts", "bash": "sh"}.get(
        language, "py"
    )
    write("statement.md", _STATEMENT.format(title=title))

    if family in {"io", "function"}:
        reference = _FUNCTION_REFERENCE if family == "function" else _IO_REFERENCE
        write(
            f"reference/solution.{ext}",
            reference if language == "python" else "// TODO: reference solution\n",
        )
        write("gen/gen.py", _GEN)
        write("validate/validate.py", _VALIDATE)
        if family == "io":
            write("grader/tests/s1.in", "1\n0\n")
            write("grader/tests/s1.out", "TODO\n")
            grader = "grader:\n  kind: tests\n  samples: [s1]\n  compare: tokens\n"
            extra = ""
        else:
            write("grader/tests/s1.json", '{"args": [], "kwargs": {}, "expected": null}\n')
            grader = "grader:\n  kind: tests\n"
            extra = "function:\n  name: solve\n"
        task_yaml = (
            f"version: 1\nname: {title}\nfamily: {family}\nlanguage: {language}\n"
            f"limits:\n  time_s: 2\nmetadata:\n  max_n: 1000\n{extra}{grader}"
        )
    elif family == "terminal":
        write("reference/solution.sh", _TERMINAL_SOLUTION)
        write("grader/run-tests.sh", _RUN_TESTS)
        write("env/setup.sh", "#!/usr/bin/env bash\nset -euo pipefail\n# TODO: build the workspace.\n")
        task_yaml = (
            f"version: 1\nname: {title}\nfamily: terminal\nlanguage: bash\n"
            "limits:\n  time_s: 30\n  grader_timeout_s: 120\n"
            "grader:\n  kind: command\n  files: grader\n  command: [bash, run-tests.sh]\n"
            "  present_during_solve: false\n  refresh: true\n  reward: { rule: exit_code }\n"
        )
    else:  # repo
        write("reference/gold.patch", "# TODO: unified diff of the gold patch\n")
        write("env/setup.sh", "#!/usr/bin/env bash\nset -euo pipefail\n# TODO: clone/build the repo.\n")
        task_yaml = (
            f"version: 1\nname: {title}\nfamily: repo\nlanguage: {language}\n"
            "limits:\n  grader_timeout_s: 300\n"
            "grader:\n  kind: command\n  files: grader\n  command: [python, -m, pytest, -q]\n"
            "repo:\n  fail_to_pass: []\n  pass_to_pass: []\n"
        )
    write("task.yaml", task_yaml)
    return created
