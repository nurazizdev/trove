"""The sandbox provider interface. Every execution of task code goes through it.

Providers:
- `docker`: the secure default whenever Docker is available.
- `local`: development only, NOT a security boundary; allowed by default only for bundled examples.
- `cloud`: E2B, experimental until credentials exist.

Rules every provider must honour:
- API keys and other secrets never enter a sandbox: the environment is built from an allowlist
  (`safe_environment`) plus the task's declared non-secret variables.
- Every exec has a wall-clock timeout with a hard kill of the whole process tree, an output cap and
  a memory cap.
- Commands name logical tools ("python", "python3", "bash", "sh", "node", "g++", "c++"); the
  provider maps them to real executables (`resolve_tool`).
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol, runtime_checkable

from trove_engine.model import Files, Limits

LOGICAL_TOOLS = ("python", "python3", "bash", "sh", "node", "g++", "c++", "git")

# Variables that may pass from the host into a local sandbox. Everything else is dropped.
SAFE_HOST_VARS = (
    "SYSTEMROOT",
    "SystemRoot",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "NUMBER_OF_PROCESSORS",
    "PROCESSOR_ARCHITECTURE",
    "LANG",
    "LC_ALL",
    "TZ",
)

SECRET_MARKERS = ("KEY", "SECRET", "TOKEN", "PASSWORD", "PASSWD", "CREDENTIAL", "AUTH", "SESSION", "COOKIE")


def looks_secret(name: str) -> bool:
    upper = name.upper()
    return any(marker in upper for marker in SECRET_MARKERS)


def safe_environment(extra: Mapping[str, str] | None = None) -> dict[str, str]:
    """A minimal environment for task code: no secrets, deterministic encoding."""
    env: dict[str, str] = {}
    for name in SAFE_HOST_VARS:
        value = os.environ.get(name)
        if value is not None:
            env[name] = value
    env.update(
        {
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUTF8": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "0",
            "LC_ALL": env.get("LC_ALL", "C.UTF-8"),
            "HOME": "",  # filled with the sandbox home by the provider
            "TROVE_SANDBOX": "1",
        }
    )
    for key, value in (extra or {}).items():
        if looks_secret(key):
            continue  # a task may not smuggle secrets into its own environment either
        env[key] = value
    return env


@dataclass(frozen=True)
class ExecResult:
    exit_code: int | None  # None when the process was killed (timeout, memory, output cap)
    stdout: bytes
    stderr: bytes
    duration_s: float
    timed_out: bool = False
    memory_exceeded: bool = False
    output_truncated: bool = False
    peak_memory_mb: float | None = None
    argv: tuple[str, ...] = ()

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out and not self.memory_exceeded


@dataclass(frozen=True)
class SandboxSpec:
    """What to create. `image` is used by container providers; `local_setup` by the local one."""

    task_root: Path | None = None
    dockerfile: str | None = None
    image: str | None = None
    local_setup: str | None = None  # bash script path relative to task_root
    network: bool = False
    limits: Limits = field(default_factory=Limits)
    env_vars: Mapping[str, str] = field(default_factory=dict)
    label: str = ""  # for logs and container names


@runtime_checkable
class Sandbox(Protocol):
    """One isolated workspace. Paths given to methods are relative to the workspace root."""

    id: str
    provider: str

    @property
    def workdir(self) -> str:
        """Absolute workspace path as seen by commands inside the sandbox."""
        ...

    def copy_in(self, files: Files, dest: str = ".") -> None:
        """Write files (relative paths) under `dest` in the workspace, creating directories."""
        ...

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
        """Run a command in the workspace. Logical tool names in argv[0] are resolved.

        `env` adds variables on top of the safe environment (secret-looking names are dropped).
        Must never raise for task-caused failures; infrastructure failures raise SandboxError.
        """
        ...

    def copy_out(self, path: str) -> bytes:
        """Read one file from the workspace. Raises FileNotFoundError if absent."""
        ...

    def snapshot(self, under: str = ".", *, max_bytes: int = 64 * 1024 * 1024) -> Files:
        """Read every regular file under `under` (relative paths, sorted). Skips symlinks."""
        ...

    def exists(self, path: str) -> bool: ...

    def delete(self, path: str) -> None: ...

    def destroy(self) -> None:
        """Remove the workspace and kill anything still running. Idempotent."""
        ...


@runtime_checkable
class SandboxProvider(Protocol):
    name: str
    secure: bool  # True only for providers that are a real security boundary

    def available(self) -> tuple[bool, str]:
        """Whether this provider can run here, and why not."""
        ...

    def create(self, spec: SandboxSpec) -> Sandbox:
        """Create a fresh workspace: run the environment setup (Dockerfile or local_setup) and copy
        nothing else. Raises SandboxError if the environment cannot be built."""
        ...

    def resolve_tool(self, name: str) -> str | None:
        """Real executable for a logical tool name inside this provider's sandboxes."""
        ...

    def notes(self) -> list[str]:
        """Limitations to print in every report (e.g. 'network isolation not enforced')."""
        ...


class SandboxError(RuntimeError):
    """Infrastructure failure (could not create, copy or exec). Never caused by candidate code."""


class UnsafeLocalError(PermissionError):
    """Raised when the local provider would run a task outside examples/ without --unsafe-local."""
