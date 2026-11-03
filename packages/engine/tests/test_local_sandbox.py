"""The local sandbox must enforce timeouts (with process-tree kill), output caps and isolation."""

import sys

import pytest

from trove_engine.model import Limits
from trove_engine.sandbox.base import SandboxSpec
from trove_engine.sandbox.local import LocalSandbox, LocalSandboxProvider


@pytest.fixture
def provider() -> LocalSandboxProvider:
    return LocalSandboxProvider()


def make(provider: LocalSandboxProvider, **limits: object) -> LocalSandbox:
    sandbox = provider.create(SandboxSpec(limits=Limits(**limits), label="test"))  # type: ignore[arg-type]
    assert isinstance(sandbox, LocalSandbox)
    return sandbox


def test_runs_python_and_captures_stdout(provider: LocalSandboxProvider) -> None:
    sb = make(provider)
    try:
        sb.copy_in({"m.py": b"print('hello')\n"})
        r = sb.exec(["python", "m.py"], timeout_s=20)
        assert r.exit_code == 0
        assert r.stdout.strip() == b"hello"
    finally:
        sb.destroy()


def test_stdin_is_delivered(provider: LocalSandboxProvider) -> None:
    sb = make(provider)
    try:
        sb.copy_in({"m.py": b"import sys; print(sum(int(x) for x in sys.stdin.read().split()))\n"})
        r = sb.exec(["python", "m.py"], timeout_s=20, stdin=b"1 2 3 4\n")
        assert r.stdout.strip() == b"10"
    finally:
        sb.destroy()


def test_timeout_kills_process_tree(provider: LocalSandboxProvider) -> None:
    sb = make(provider)
    try:
        sb.copy_in({"spin.py": b"import time\nwhile True:\n    time.sleep(0.05)\n"})
        r = sb.exec(["python", "spin.py"], timeout_s=1.0)
        assert r.timed_out
        assert r.exit_code is None
        assert r.duration_s < 10
    finally:
        sb.destroy()


def test_timeout_kills_grandchildren(provider: LocalSandboxProvider) -> None:
    # A parent that spawns a long-lived child must not keep the pipes open past the timeout.
    sb = make(provider)
    try:
        sb.copy_in(
            {
                "child.py": b"import time\nwhile True:\n    time.sleep(0.05)\n",
                "parent.py": (
                    b"import subprocess, sys, time\n"
                    b"subprocess.Popen([sys.executable, 'child.py'])\n"
                    b"time.sleep(60)\n"
                ),
            }
        )
        r = sb.exec(["python", "parent.py"], timeout_s=2.0)
        assert r.timed_out
        assert r.duration_s < 12
    finally:
        sb.destroy()


def test_output_cap(provider: LocalSandboxProvider) -> None:
    sb = make(provider, output_kb=16)
    try:
        sb.copy_in({"flood.py": b"import sys\nwhile True:\n    sys.stdout.write('x'*4096)\n"})
        r = sb.exec(["python", "flood.py"], timeout_s=20)
        assert r.output_truncated
        assert len(r.stdout) <= 32 * 1024
    finally:
        sb.destroy()


def test_nonzero_exit_is_reported(provider: LocalSandboxProvider) -> None:
    sb = make(provider)
    try:
        sb.copy_in({"boom.py": b"raise SystemExit(3)\n"})
        r = sb.exec(["python", "boom.py"], timeout_s=20)
        assert r.exit_code == 3
        assert not r.ok
    finally:
        sb.destroy()


def test_secrets_scrubbed(provider: LocalSandboxProvider, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-should-not-leak")
    monkeypatch.setenv("MY_SECRET_TOKEN", "nope")
    sb = make(provider)
    try:
        sb.copy_in({"env.py": b"import os\nprint(sorted(os.environ))\n"})
        r = sb.exec(["python", "env.py"], timeout_s=20)
        assert b"ANTHROPIC_API_KEY" not in r.stdout
        assert b"MY_SECRET_TOKEN" not in r.stdout
    finally:
        sb.destroy()


def test_path_escape_blocked(provider: LocalSandboxProvider) -> None:
    sb = make(provider)
    try:
        with pytest.raises(Exception):  # noqa: B017, PT011
            sb.copy_out("../../etc/passwd")
    finally:
        sb.destroy()


def test_python3_shim_resolves_task_python_in_bash(provider: LocalSandboxProvider) -> None:
    # Inside a shell grader, bare `python3` must be the engine's interpreter (which has pytest),
    # never MSYS2's Python on Windows. This is what keeps clean command-grader tasks from
    # spuriously failing and being marked BROKEN.
    from trove_engine.toolchain import find_bash

    if not find_bash().path:
        pytest.skip("no bash available")
    sb = make(provider)
    try:
        sb.copy_in({"check.sh": b'python3 -c "import pytest, sys; print(sys.executable)"\n'})
        r = sb.exec(["bash", "check.sh"], timeout_s=60)
        assert r.exit_code == 0, r.stderr.decode("utf-8", "replace")
        assert b"venv" in r.stdout.lower() or sys.prefix.encode() in r.stdout or b"python" in r.stdout.lower()
    finally:
        sb.destroy()


@pytest.mark.skipif(sys.platform != "win32", reason="Job Object is Windows-only")
def test_memory_cap_windows(provider: LocalSandboxProvider) -> None:
    sb = make(provider, memory_mb=128)
    try:
        sb.copy_in(
            {
                "eat.py": b"x = bytearray(512*1024*1024)\n"
                b"for i in range(0, len(x), 4096): x[i]=1\nprint(len(x))\n"
            }
        )
        r = sb.exec(["python", "eat.py"], timeout_s=30, memory_mb=128)
        # Either the allocation fails (MemoryError -> nonzero) or the job kills it; never success.
        assert not r.ok
    finally:
        sb.destroy()
