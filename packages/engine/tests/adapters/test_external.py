"""The external-format adapters must load CP, SWE-bench and terminal formats into canonical Tasks."""

import json
from pathlib import Path

import pytest

from trove_engine.adapters import detect_format, load_tasks


def test_cp_folder(tmp_path: Path) -> None:
    root = tmp_path / "a-plus-b"
    (root / "tests").mkdir(parents=True)
    (root / "solution.py").write_text("a,b=map(int,input().split())\nprint(a+b)\n", encoding="utf-8")
    (root / "statement.txt").write_text("Add two numbers.\n", encoding="utf-8")
    (root / "tests" / "1.in").write_text("2 3\n", encoding="utf-8")
    (root / "tests" / "1.out").write_text("5\n", encoding="utf-8")
    (root / "tests" / "2.in").write_text("10 20\n", encoding="utf-8")
    (root / "tests" / "2.out").write_text("30\n", encoding="utf-8")
    assert detect_format(root) == "cp"
    fmt, tasks = load_tasks(root)
    assert fmt == "cp"
    assert len(tasks) == 1
    task = tasks[0]
    assert task.family == "io"
    assert task.reference.entry == "solution.py"
    assert len(task.grader.tests) == 2
    assert task.content_hash.startswith("sha256:")


def test_swebench_record(tmp_path: Path) -> None:
    record = {
        "instance_id": "proj__123",
        "repo": "acme/widget",
        "base_commit": "abc123",
        "problem_statement": "Fix the date parser.",
        "patch": "--- a/x.py\n+++ b/x.py\n@@\n-bad\n+good\n",
        "test_patch": "--- a/test_x.py\n+++ b/test_x.py\n@@\n+def test(): pass\n",
        "FAIL_TO_PASS": ["test_x.py::test_a"],
        "PASS_TO_PASS": ["test_x.py::test_b"],
    }
    path = tmp_path / "instance.jsonl"
    path.write_text(json.dumps(record) + "\n", encoding="utf-8")
    fmt, tasks = load_tasks(path)
    assert fmt == "swebench"
    task = tasks[0]
    assert task.family == "repo"
    assert task.reference.kind == "patch"
    assert task.repo is not None
    assert task.repo.fail_to_pass == ("test_x.py::test_a",)
    assert task.env.network is True


def test_terminal_task(tmp_path: Path) -> None:
    root = tmp_path / "make-file"
    root.mkdir()
    (root / "instruction.md").write_text("Create out.txt containing hello.\n", encoding="utf-8")
    (root / "solution.sh").write_text("echo hello > out.txt\n", encoding="utf-8")
    (root / "run-tests.sh").write_text("grep -q hello out.txt\n", encoding="utf-8")
    assert detect_format(root) == "terminal"
    fmt, tasks = load_tasks(root)
    assert fmt == "terminal"
    task = tasks[0]
    assert task.family == "terminal"
    assert task.reference.kind == "script"
    assert task.grader.command == ("bash", "run-tests.sh")


def test_verifiers_requires_package(tmp_path: Path) -> None:
    root = tmp_path / "env"
    root.mkdir()
    (root / "environment.py").write_text("import verifiers\n", encoding="utf-8")
    from trove_engine.adapters import load_tasks as lt

    assert detect_format(root) == "verifiers"
    with pytest.raises(ValueError, match="verifiers"):
        lt(root)
