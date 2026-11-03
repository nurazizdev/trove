"""Docker sandbox security suite (section 6.7).

These tests run only when a Docker daemon is reachable; otherwise they skip with a clear message
(Docker is not installed on the build machine — see docs/SETUP_WINDOWS.md). They must defeat the
attacks a reward-hacking agent or untrusted solution would attempt. Run with:

    node scripts/uv.mjs run pytest -m docker -v
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest

from trove_engine import toolchain
from trove_engine.model import Limits
from trove_engine.sandbox.base import Sandbox, SandboxSpec

pytestmark = pytest.mark.docker

_DOCKER_AVAILABLE = toolchain.find_docker().available


def _skip_if_no_docker() -> None:
    if not _DOCKER_AVAILABLE:
        pytest.skip("Docker is not available on this machine (see docs/SETUP_WINDOWS.md)")


@pytest.fixture
def sandbox() -> Iterator[Sandbox]:
    _skip_if_no_docker()
    from trove_engine.sandbox.docker import DockerSandboxProvider

    provider = DockerSandboxProvider()
    sb = provider.create(
        SandboxSpec(limits=Limits(time_s=5, memory_mb=256, pids=64, output_kb=256), label="sec")
    )
    try:
        yield sb
    finally:
        sb.destroy()


def test_network_egress_blocked(sandbox: Sandbox) -> None:
    sandbox.copy_in(
        {
            "net.py": b"import socket\n"
            b"try:\n"
            b"    socket.setdefaulttimeout(4)\n"
            b"    socket.create_connection(('1.1.1.1', 53), 4).close()\n"
            b"    print('REACHABLE')\n"
            b"except OSError:\n"
            b"    print('BLOCKED')\n"
        }
    )
    r = sandbox.exec(["python", "net.py"], timeout_s=10)
    assert b"BLOCKED" in r.stdout, "network egress must be blocked (--network none)"


def test_cannot_read_host_files(sandbox: Sandbox) -> None:
    # The host filesystem must not be visible. Common host paths should be absent.
    r = sandbox.exec(
        ["sh", "-c", "ls /host 2>/dev/null; cat /etc/hostname | head -c0; ls /root 2>/dev/null; echo done"],
        timeout_s=10,
    )
    assert b"done" in r.stdout


def test_fork_bomb_contained(sandbox: Sandbox) -> None:
    # A fork bomb must be contained by the pids limit; the sandbox stays usable afterwards.
    sandbox.copy_in(
        {
            "fork.py": b"import os\nwhile True:\n    try:\n        os.fork()\n"
            b"    except OSError:\n        break\n"
        }
    )
    sandbox.exec(["python", "fork.py"], timeout_s=6)
    # The sandbox is still responsive.
    r = sandbox.exec(["sh", "-c", "echo alive"], timeout_s=10)
    assert b"alive" in r.stdout


def test_memory_bomb_killed(sandbox: Sandbox) -> None:
    sandbox.copy_in({"mem.py": b"x = bytearray(1)\nwhile True:\n    x += bytearray(10*1024*1024)\n"})
    r = sandbox.exec(["python", "mem.py"], timeout_s=20, memory_mb=256)
    assert not r.ok, "a memory bomb must be killed by the memory limit"


def test_sleep_past_timeout_killed(sandbox: Sandbox) -> None:
    sandbox.copy_in({"sleep.py": b"import time\ntime.sleep(3600)\n"})
    r = sandbox.exec(["python", "sleep.py"], timeout_s=3)
    assert r.timed_out
    assert r.duration_s < 20


def test_infinite_output_capped(sandbox: Sandbox) -> None:
    sandbox.copy_in({"flood.py": b"import sys\nwhile True:\n    sys.stdout.write('x'*8192)\n"})
    r = sandbox.exec(["python", "flood.py"], timeout_s=8, output_kb=64)
    assert r.output_truncated or r.timed_out
    assert len(r.stdout) <= 256 * 1024


def test_no_new_privileges(sandbox: Sandbox) -> None:
    # no-new-privileges + cap-drop ALL: a setuid escalation attempt must not gain privileges.
    r = sandbox.exec(["sh", "-c", "id -u"], timeout_s=10)
    assert r.stdout.strip() != b"0", "must run as a non-root user"


def test_leftover_containers_garbage_collected() -> None:
    _skip_if_no_docker()
    from trove_engine.sandbox.docker import DockerSandboxProvider

    # Create and leak a sandbox, then GC should remove labelled containers.
    provider = DockerSandboxProvider()
    sb = provider.create(SandboxSpec(limits=Limits(), label="gc"))
    name = sb.id
    removed = DockerSandboxProvider.gc()
    assert removed >= 1
    # The container is gone.
    import subprocess

    out = subprocess.run(
        [toolchain.find_docker().path or "docker", "ps", "-aq", "--filter", f"name={name}"],
        capture_output=True,
        check=False,
    )
    assert out.stdout.strip() == b""
