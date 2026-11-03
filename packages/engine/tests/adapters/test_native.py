import json
from pathlib import Path

import pytest

from trove_engine.adapters import load_tasks
from trove_engine.adapters.hashing import hash_directory
from trove_engine.adapters.native import TaskFormatError, load_task


def write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(text.encode("utf-8"))


def make_io_task(root: Path) -> Path:
    write(root, "task.yaml", "family: io\nlanguage: python\ngrader:\n  kind: tests\n  samples: [s1]\n")
    write(root, "statement.md", "Sum two numbers.\n")
    write(root, "reference/solution.py", "a,b=map(int,input().split())\nprint(a+b)\n")
    write(root, "grader/tests/s1.in", "1 2\n")
    write(root, "grader/tests/s1.out", "3\n")
    write(root, "grader/tests/t2.in", "-5 5\r\n")
    write(root, "grader/tests/t2.out", "0\n")
    return root


def test_io_task_loads(tmp_path: Path) -> None:
    task = load_task(make_io_task(tmp_path / "sum"))
    assert task.id == "sum"
    assert task.family == "io"
    assert task.reference.entry == "solution.py"
    assert [t.id for t in task.grader.tests] == ["s1", "t2"]
    assert task.grader.tests[0].sample
    assert task.grader.tests[1].input == b"-5 5\n"  # CRLF normalized
    assert task.content_hash.startswith("sha256:")


def test_hash_ignores_line_endings_and_fixture_yaml(tmp_path: Path) -> None:
    a = make_io_task(tmp_path / "a")
    b = make_io_task(tmp_path / "b")
    write(b, "grader/tests/s1.in", "1 2\r\n")
    write(b, "fixture.yaml", "kind: clean\n")
    assert hash_directory(a) == hash_directory(b)
    write(b, "grader/tests/s1.out", "4\n")
    assert hash_directory(a) != hash_directory(b)


def test_function_task_and_dataset(tmp_path: Path) -> None:
    root = tmp_path / "ds" / "group" / "double"
    write(
        root,
        "task.yaml",
        "family: function\nlanguage: python\nfunction: {name: double}\ngrader: {kind: tests}\n",
    )
    write(root, "reference/solution.py", "def double(x):\n    return 2 * x\n")
    write(root, "grader/tests/a.json", json.dumps({"args": [2], "expected": 4}))
    make_io_task(tmp_path / "ds" / "sum")
    fmt, tasks = load_tasks(tmp_path / "ds")
    assert fmt == "native"
    assert sorted(t.id for t in tasks) == ["group/double", "sum"]
    double = next(t for t in tasks if t.id == "group/double")
    assert double.function is not None
    assert double.function.name == "double"
    assert double.grader.compare == "json"
    assert double.grader.tests[0].input == b'{"args":[2],"kwargs":{}}'


def test_command_grader_and_errors(tmp_path: Path) -> None:
    root = tmp_path / "cmd"
    write(
        root,
        "task.yaml",
        "family: terminal\ngrader:\n  kind: command\n  command: [bash, run-tests.sh]\n"
        "  present_during_solve: true\n  refresh: false\n",
    )
    write(root, "reference/solution.sh", "echo hi > out.txt\n")
    write(root, "grader/run-tests.sh", "grep -q hi out.txt\n")
    task = load_task(root)
    assert task.reference.kind == "script"
    assert task.grader.command == ("bash", "run-tests.sh")
    assert task.grader.present_during_solve
    assert not task.grader.refresh

    write(root, "task.yaml", "family: terminal\nbogus: 1\n")
    with pytest.raises(TaskFormatError, match="unknown keys"):
        load_task(root)
