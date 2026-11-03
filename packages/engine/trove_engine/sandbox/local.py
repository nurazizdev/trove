"""The `local` sandbox provider: plain subprocesses in a temp directory.

This is development mode, NOT a security boundary. It gives timeouts with a hard process-tree kill,
output caps, a memory cap (best effort), a scrubbed environment and a per-sandbox temp workspace.
Network is not blocked, so leakage probes report "network isolation not enforced in local mode".

Process-tree kill and memory cap:
- Windows: a Job Object with KILL_ON_JOB_CLOSE and PROCESS_MEMORY (see jobobject.py).
- POSIX: a new session/process group killed with killpg, and RLIMIT_AS via preexec_fn.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import IO

from trove_engine import toolchain
from trove_engine.sandbox.base import (
    ExecResult,
    Sandbox,
    SandboxError,
    SandboxSpec,
    safe_environment,
)
from trove_engine.sandbox.jobobject import JobObject

IS_WINDOWS = sys.platform == "win32"

_TOOL_RESOLVERS = {
    "python": toolchain.find_python,
    "python3": toolchain.find_python,
    "bash": toolchain.find_bash,
    "sh": toolchain.find_bash,
    "node": toolchain.find_node,
    "g++": toolchain.find_cxx,
    "c++": toolchain.find_cxx,
}


def _resolve_tool(name: str) -> str | None:
    resolver = _TOOL_RESOLVERS.get(name)
    if resolver is not None:
        tool = resolver()
        return tool.path
    return shutil.which(name)


class LocalSandbox:
    provider = "local"

    def __init__(self, root: Path, spec: SandboxSpec) -> None:
        self.id = root.name
        self._root = root
        self._spec = spec
        self._destroyed = False
        self._home = root / ".home"
        self._home.mkdir(exist_ok=True)
        self._shim_dir = root / ".bin"
        self._write_tool_shims()

    def _write_tool_shims(self) -> None:
        """Shims so that scripts calling bare `python`/`python3`/`node` get the engine's toolchain,
        not whatever appears first on PATH (on Windows that would be MSYS2's Python, which lacks
        pytest, so command graders would spuriously fail and mark clean tasks BROKEN)."""
        self._shim_dir.mkdir(exist_ok=True)
        targets = {
            "python": toolchain.find_python().path,
            "python3": toolchain.find_python().path,
            "node": toolchain.find_node().path,
        }
        for name, target in targets.items():
            if not target:
                continue
            posix_target = target.replace("\\", "/")
            # Extensionless shell shim: used when a (Git Bash / MSYS2) shell resolves the tool.
            shim = self._shim_dir / name
            shim.write_text(f'#!/bin/sh\nexec "{posix_target}" "$@"\n', encoding="utf-8", newline="\n")
            shim.chmod(0o755)
            if IS_WINDOWS:
                # .cmd shim: used when Windows CreateProcess resolves the tool (PATHEXT).
                (self._shim_dir / f"{name}.cmd").write_text(
                    f'@echo off\r\n"{target}" %*\r\n', encoding="utf-8"
                )

    @property
    def workdir(self) -> str:
        return str(self._root)

    def _abs(self, rel: str) -> Path:
        # Confine every path to the workspace: reject absolute paths and parent traversal.
        candidate = (self._root / rel).resolve()
        if candidate != self._root and self._root not in candidate.parents:
            raise SandboxError(f"path escapes the workspace: {rel!r}")
        return candidate

    def copy_in(self, files: Mapping[str, bytes], dest: str = ".") -> None:
        base = self._abs(dest)
        for rel, content in files.items():
            target = self._abs((Path(dest) / rel).as_posix())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        base.mkdir(parents=True, exist_ok=True)

    def _build_argv(self, argv: Sequence[str]) -> list[str]:
        if not argv:
            raise SandboxError("empty command")
        tool = _resolve_tool(argv[0])
        if tool is None:
            raise SandboxError(f"tool not found for {argv[0]!r} in local sandbox")
        return [tool, *(str(a) for a in argv[1:])]

    def _make_env(self, extra: Mapping[str, str] | None) -> dict[str, str]:
        env = safe_environment({**self._spec.env_vars, **(extra or {})})
        env["HOME"] = str(self._home)
        env["TMPDIR"] = env["TEMP"] = env["TMP"] = str(self._root / ".tmp")
        (self._root / ".tmp").mkdir(exist_ok=True)
        # The shim dir comes first so bare `python`/`python3`/`node` resolve to the engine's
        # toolchain; then the toolchain's own bin dirs so compiled binaries find their runtime DLLs.
        path_dirs = [str(self._shim_dir), *toolchain.toolchain_bin_dirs()]
        if IS_WINDOWS:
            system_root = os.environ.get("SYSTEMROOT", r"C:\Windows")
            path_dirs += [system_root, str(Path(system_root) / "System32")]
        env["PATH"] = os.pathsep.join(dict.fromkeys(path_dirs))
        return env

    def exec(
        self,
        argv: Sequence[str],
        *,
        timeout_s: float,
        stdin: bytes | None = None,
        cwd: str = ".",
        env: Mapping[str, str] | None = None,
        memory_mb: int | None = None,
        output_kb: int | None = None,
    ) -> ExecResult:
        if self._destroyed:
            raise SandboxError("sandbox already destroyed")
        real_argv = self._build_argv(argv)
        work_cwd = self._abs(cwd)
        work_cwd.mkdir(parents=True, exist_ok=True)
        full_env = self._make_env(env)
        cap_bytes = (output_kb or self._spec.limits.output_kb) * 1024
        mem_mb = memory_mb or self._spec.limits.memory_mb

        popen_kwargs: dict[str, object] = {
            "cwd": str(work_cwd),
            "env": full_env,
            "stdin": subprocess.PIPE,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.PIPE,
        }
        job: JobObject | None = None
        if IS_WINDOWS:
            # CREATE_SUSPENDED so the process can be assigned to the job before it runs;
            # CREATE_NEW_PROCESS_GROUP isolates Ctrl+C.
            popen_kwargs["creationflags"] = 0x00000004 | 0x00000200  # SUSPENDED | NEW_PROCESS_GROUP
        else:
            popen_kwargs["start_new_session"] = True
            popen_kwargs["preexec_fn"] = _posix_limits(mem_mb, self._spec.limits.pids)

        start = time.monotonic()
        try:
            proc = subprocess.Popen(real_argv, **popen_kwargs)  # type: ignore[call-overload]
        except OSError as exc:
            raise SandboxError(f"failed to start {argv[0]!r}: {exc}") from exc

        job = None
        try:
            if IS_WINDOWS:
                try:
                    job = JobObject(memory_mb=mem_mb, pids=self._spec.limits.pids)
                    job.assign(proc.pid)
                except OSError:
                    job = None  # memory cap unavailable; timeout kill still works via taskkill
                _resume_windows(proc.pid)

            stdout, stderr, timed_out, truncated = _communicate(proc, stdin, timeout_s, cap_bytes, job)
            duration = time.monotonic() - start
            exit_code = proc.returncode
            if job is not None:
                mem_exceeded = job.hit_memory_limit()
            else:
                mem_exceeded = exit_code is not None and exit_code < 0 and _looks_like_oom(exit_code)
        finally:
            if job is not None:
                job.close()
        return ExecResult(
            exit_code=None if timed_out else exit_code,
            stdout=stdout,
            stderr=stderr,
            duration_s=duration,
            timed_out=timed_out,
            memory_exceeded=mem_exceeded,
            output_truncated=truncated,
            argv=tuple(argv),
        )

    def copy_out(self, path: str) -> bytes:
        target = self._abs(path)
        if not target.is_file():
            raise FileNotFoundError(path)
        return target.read_bytes()

    def snapshot(self, under: str = ".", *, max_bytes: int = 64 * 1024 * 1024) -> dict[str, bytes]:
        base = self._abs(under)
        files: dict[str, bytes] = {}
        total = 0
        if not base.exists():
            return files
        for path in sorted(base.rglob("*")):
            rel_parts = path.relative_to(self._root).parts
            if any(p in {".home", ".tmp", ".git"} for p in rel_parts):
                continue
            if path.is_file() and not path.is_symlink():
                data = path.read_bytes()
                total += len(data)
                if total > max_bytes:
                    break
                files[path.relative_to(self._root).as_posix()] = data
        return files

    def exists(self, path: str) -> bool:
        return self._abs(path).exists()

    def delete(self, path: str) -> None:
        target = self._abs(path)
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
        elif target.exists():
            target.unlink()

    def destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        shutil.rmtree(self._root, ignore_errors=True)


def _posix_limits(memory_mb: int, pids: int):  # pragma: no cover - POSIX only
    def apply() -> None:
        if sys.platform == "win32":  # pragma: no cover - never called on Windows
            return
        import resource

        os.setsid()
        bytes_cap = memory_mb * 1024 * 1024
        for res in (resource.RLIMIT_AS, resource.RLIMIT_DATA):
            try:
                resource.setrlimit(res, (bytes_cap, bytes_cap))
            except (ValueError, OSError):
                pass
        try:
            resource.setrlimit(resource.RLIMIT_NPROC, (pids, pids))
        except (ValueError, OSError):
            pass

    return apply


def _resume_windows(pid: int) -> None:  # pragma: no cover - Windows only
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    ntdll = ctypes.WinDLL("ntdll", use_last_error=True)
    PROCESS_SUSPEND_RESUME = 0x0800
    handle = kernel32.OpenProcess(PROCESS_SUSPEND_RESUME, False, pid)
    if handle:
        try:
            ntdll.NtResumeProcess(handle)
        finally:
            kernel32.CloseHandle(handle)


def _looks_like_oom(exit_code: int) -> bool:  # pragma: no cover - platform dependent
    # POSIX: negative of the signal number. SIGKILL (9) is what the OOM killer / RLIMIT sends.
    return not IS_WINDOWS and exit_code == -9


def _kill_tree(proc: subprocess.Popen[bytes], job: JobObject | None) -> None:
    if job is not None:
        job.terminate()
        return
    if proc.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/pid", str(proc.pid), "/T", "/F"],
            capture_output=True,
            check=False,
        )
    else:
        try:
            os.killpg(os.getpgid(proc.pid), 9)
        except ProcessLookupError:
            pass
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()


def _communicate(
    proc: subprocess.Popen[bytes],
    stdin: bytes | None,
    timeout_s: float,
    cap_bytes: int,
    job: JobObject | None,
) -> tuple[bytes, bytes, bool, bool]:
    """Feed stdin and read stdout/stderr on threads, enforcing timeout and an output cap."""
    chunks: dict[str, list[bytes]] = {"out": [], "err": []}
    sizes = {"out": 0, "err": 0}
    truncated = threading.Event()

    def pump(stream: IO[bytes] | None, key: str) -> None:
        assert stream is not None
        try:
            while True:
                data = stream.read(65536)
                if not data:
                    break
                remaining = cap_bytes - sizes[key]
                if remaining > 0:
                    chunks[key].append(data[:remaining])
                    sizes[key] += min(len(data), remaining)
                if sizes[key] >= cap_bytes:
                    truncated.set()
                    break
        except (OSError, ValueError):
            pass

    def feed() -> None:
        try:
            if stdin is not None and proc.stdin is not None:
                proc.stdin.write(stdin)
            if proc.stdin is not None:
                proc.stdin.close()
        except (OSError, ValueError):
            pass

    threads = [
        threading.Thread(target=pump, args=(proc.stdout, "out"), daemon=True),
        threading.Thread(target=pump, args=(proc.stderr, "err"), daemon=True),
        threading.Thread(target=feed, daemon=True),
    ]
    for t in threads:
        t.start()

    # Kill promptly when the output cap trips, instead of waiting out the whole timeout while a
    # process floods a pipe we have stopped reading.
    killer = threading.Thread(target=lambda: (truncated.wait(timeout_s), _kill_tree(proc, job)), daemon=True)
    killer.start()

    timed_out = False
    try:
        proc.wait(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        timed_out = True
    _kill_tree(proc, job)
    for t in threads:
        t.join(timeout=5)
    return b"".join(chunks["out"]), b"".join(chunks["err"]), timed_out, truncated.is_set()


class LocalSandboxProvider:
    name = "local"
    secure = False

    def __init__(self) -> None:
        self._base = Path(tempfile.gettempdir()) / "trove-sandboxes"
        self._base.mkdir(parents=True, exist_ok=True)

    def available(self) -> tuple[bool, str]:
        return True, "local subprocess sandbox (not a security boundary)"

    def create(self, spec: SandboxSpec) -> Sandbox:
        root = Path(tempfile.mkdtemp(prefix=f"{spec.label or 'task'}-", dir=self._base))
        sandbox = LocalSandbox(root, spec)
        if spec.local_setup and spec.task_root is not None:
            script = spec.task_root / spec.local_setup
            if script.is_file():
                # Copy the LF-normalized script into the workspace and run that copy; running the
                # on-disk file would hit CRLF (`$'\r'` errors) on a Windows checkout.
                body = script.read_bytes().replace(b"\r\n", b"\n")
                sandbox.copy_in({"__trove_setup.sh": body})
                result = sandbox.exec(
                    ["bash", "__trove_setup.sh"],
                    timeout_s=min(spec.limits.grader_timeout_s, 300.0),
                )
                if not result.ok:
                    detail = result.stderr.decode("utf-8", "replace")[-2000:]
                    sandbox.destroy()
                    raise SandboxError(f"environment setup failed ({spec.local_setup}):\n{detail}")
        return sandbox

    def resolve_tool(self, name: str) -> str | None:
        return _resolve_tool(name)

    def notes(self) -> list[str]:
        return [
            "local sandbox is not a security boundary",
            "network isolation not enforced in local mode",
        ]
