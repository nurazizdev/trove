"""Locate the interpreters and compilers that run task code, with Windows-specific care.

Pitfalls handled here:
- `C:\\Windows\\System32\\bash.exe` is the WSL launcher, not a shell; Git Bash is resolved instead.
- `python` on PATH may be a different interpreter than the engine's; task code runs with an
  explicit, recorded interpreter path.
- MSYS2 g++ binaries need the toolchain's DLL directory; candidates are linked with `-static`
  where the toolchain supports it, and the compiler's bin directory is kept on the sandbox PATH.
"""

from __future__ import annotations

import functools
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

IS_WINDOWS = sys.platform == "win32"


@dataclass(frozen=True)
class Tool:
    name: str
    path: str | None
    version: str | None = None
    note: str | None = None

    @property
    def available(self) -> bool:
        return self.path is not None


def _version_of(argv: list[str], timeout: float = 10.0) -> str | None:
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    text = (proc.stdout or proc.stderr or "").strip().splitlines()
    return text[0].strip() if text else None


def _is_wsl_launcher(path: str) -> bool:
    lowered = path.replace("/", "\\").lower()
    return lowered.endswith("\\system32\\bash.exe") or "\\windowsapps\\" in lowered


@functools.cache
def find_bash() -> Tool:
    """Find a real bash. On Windows that means Git Bash or MSYS2, never the WSL launcher."""
    override = os.environ.get("TROVE_BASH")
    if override and Path(override).is_file():
        return Tool("bash", override, _version_of([override, "--version"]), "from TROVE_BASH")
    if not IS_WINDOWS:
        found = shutil.which("bash")
        return Tool("bash", found, _version_of([found, "--version"]) if found else None)
    candidates: list[Path] = []
    git = shutil.which("git")
    if git:
        git_root = Path(git).resolve().parent.parent  # ...\Git\cmd\git.exe -> ...\Git
        candidates += [git_root / "bin" / "bash.exe", git_root / "usr" / "bin" / "bash.exe"]
    for base in (os.environ.get("PROGRAMFILES"), os.environ.get("PROGRAMW6432"), r"C:\Program Files"):
        if base:
            candidates.append(Path(base) / "Git" / "bin" / "bash.exe")
    candidates += [Path(r"C:\msys64\usr\bin\bash.exe")]
    for candidate in candidates:
        if candidate.is_file() and not _is_wsl_launcher(str(candidate)):
            path = str(candidate)
            return Tool("bash", path, _version_of([path, "--version"]), "Git Bash / MSYS2")
    return Tool("bash", None, None, "Git Bash not found; terminal tasks need bash (install Git for Windows)")


@functools.cache
def find_python() -> Tool:
    """The interpreter that runs Python task code in the local sandbox.

    Defaults to the engine's own interpreter so pytest-based graders have pytest available.
    Override with TROVE_TASK_PYTHON.
    """
    override = os.environ.get("TROVE_TASK_PYTHON")
    path = override if override and Path(override).is_file() else sys.executable
    return Tool(
        "python", path, _version_of([path, "--version"]), "from TROVE_TASK_PYTHON" if override else None
    )


@functools.cache
def find_node() -> Tool:
    path = os.environ.get("TROVE_NODE") or shutil.which("node")
    return Tool("node", path, _version_of([path, "--version"]) if path else None)


@functools.cache
def find_cxx() -> Tool:
    """A C++ compiler (g++ or clang++)."""
    for name in (os.environ.get("TROVE_CXX"), "g++", "clang++"):
        if not name:
            continue
        path = name if Path(name).is_file() else shutil.which(name)
        if path:
            return Tool("c++", path, _version_of([path, "--version"]))
    return Tool("c++", None, None, "no C++ compiler found; C++ tasks are skipped")


@functools.cache
def cxx_static_supported() -> bool:
    """Whether `-static` links work (avoids DLL-path failures for MSYS2 binaries on Windows)."""
    cxx = find_cxx()
    if not cxx.path:
        return False
    import tempfile

    with tempfile.TemporaryDirectory(prefix="trove-cxx-") as tmp:
        src = Path(tmp) / "probe.cpp"
        src.write_text("#include <iostream>\nint main(){std::cout<<1;}\n", encoding="utf-8")
        out = Path(tmp) / ("probe.exe" if IS_WINDOWS else "probe")
        try:
            proc = subprocess.run(
                [cxx.path, "-O2", "-static", str(src), "-o", str(out)],
                capture_output=True,
                timeout=120,
                check=False,
            )
        except (OSError, subprocess.SubprocessError):
            return False
        if proc.returncode != 0 or not out.exists():
            return False
        try:
            run = subprocess.run([str(out)], capture_output=True, timeout=10, check=False, env={})
        except (OSError, subprocess.SubprocessError):
            return False
        return run.returncode == 0 and run.stdout.strip() == b"1"


def toolchain_bin_dirs() -> list[str]:
    """Directories that must stay on PATH inside the local sandbox for compiled code to load."""
    dirs: list[str] = []
    for tool in (find_cxx(), find_node(), find_python()):
        if tool.path:
            parent = str(Path(tool.path).parent)
            if parent not in dirs:
                dirs.append(parent)
    bash = find_bash()
    if bash.path:
        # Git Bash's coreutils live next to bash (usr/bin); keep both so scripts find `cat`, `diff`...
        bash_dir = Path(bash.path).parent
        for d in (bash_dir, bash_dir.parent / "usr" / "bin", bash_dir.parent / "bin"):
            if d.is_dir() and str(d) not in dirs:
                dirs.append(str(d))
    return dirs


@functools.cache
def find_docker() -> Tool:
    path = shutil.which("docker")
    if not path:
        return Tool("docker", None, None, "Docker is not installed")
    version = _version_of([path, "version", "--format", "{{.Server.Version}}"], timeout=15)
    if not version or "error" in version.lower() or "cannot connect" in version.lower():
        return Tool("docker", None, None, "Docker CLI found but the daemon is not reachable")
    return Tool("docker", path, version)


@functools.cache
def docker_has_gvisor() -> bool:
    docker = find_docker()
    if not docker.path:
        return False
    info = _version_of([docker.path, "info", "--format", "{{json .Runtimes}}"], timeout=15) or ""
    return "runsc" in info
