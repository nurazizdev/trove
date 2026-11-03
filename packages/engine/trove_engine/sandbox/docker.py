"""The `docker` sandbox provider: the secure default whenever Docker is available.

Hardening (section 6.7 of the brief): --network none by default, read-only root with a tmpfs
workdir, CPU/memory/pids limits, --cap-drop ALL, --security-opt no-new-privileges, the default
seccomp profile, a non-root user, wall-clock timeouts with a hard kill, output caps, no host mounts
except the copied task, the gVisor (runsc) runtime when available, and container garbage collection.

The container is created detached and kept alive with a sleep; each `exec` is a `docker exec` with
its own timeout. Files move in and out with `docker cp`. This keeps one environment per candidate
grade, matching how an RL harness grades.
"""

from __future__ import annotations

import json
import subprocess
import tarfile
import time
import uuid
from collections.abc import Mapping, Sequence
from io import BytesIO
from pathlib import PurePosixPath

from trove_engine import toolchain
from trove_engine.sandbox.base import (
    ExecResult,
    Sandbox,
    SandboxError,
    SandboxSpec,
    looks_secret,
    safe_environment,
)

BASE_IMAGE = "trove/sandbox:base"
# A small image with python3, g++, node and bash. Built on demand from this Dockerfile text so the
# engine never depends on pulling a specific tag the founder has not chosen.
# Debian bookworm's `nodejs` is v18, too old for `node solution.ts` type-stripping. The base
# image pulls Node 22 from NodeSource so JS and TS tasks behave like the local Node 24 toolchain.
BASE_DOCKERFILE = """
FROM debian:bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends \\
      python3 python3-pip python3-pytest g++ git curl ca-certificates coreutils \\
    && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \\
    && apt-get install -y --no-install-recommends nodejs \\
    && rm -rf /var/lib/apt/lists/* \\
    && useradd --create-home --uid 1000 trove
ENV PYTHONIOENCODING=utf-8 PYTHONUTF8=1 PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0
WORKDIR /workspace
"""

TOOL_PATHS = {
    "python": "python3",
    "python3": "python3",
    "bash": "bash",
    "sh": "sh",
    "node": "node",
    "g++": "g++",
    "c++": "g++",
    "git": "git",
}


def _docker() -> str:
    tool = toolchain.find_docker()
    if not tool.path:
        raise SandboxError(tool.note or "Docker is not available")
    return tool.path


def _run_docker(
    args: list[str], *, timeout: float, stdin: bytes | None = None
) -> subprocess.CompletedProcess[bytes]:
    return subprocess.run(
        [_docker(), *args],
        input=stdin,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


class DockerSandbox:
    provider = "docker"

    def __init__(self, container: str, spec: SandboxSpec, runtime: str | None) -> None:
        self.id = container
        self._container = container
        self._spec = spec
        self._runtime = runtime
        self._destroyed = False

    @property
    def workdir(self) -> str:
        return "/workspace"

    @staticmethod
    def _safe_rel(rel: str) -> PurePosixPath:
        p = PurePosixPath(rel)
        if p.is_absolute() or ".." in p.parts:
            raise SandboxError(f"path escapes the workspace: {rel!r}")
        return p

    def copy_in(self, files: Mapping[str, bytes], dest: str = ".") -> None:
        if not files:
            return
        base = PurePosixPath("/workspace") / self._safe_rel(dest)
        buf = BytesIO()
        with tarfile.open(fileobj=buf, mode="w") as tar:
            for rel, content in files.items():
                rel_path = self._safe_rel(rel)
                info = tarfile.TarInfo(name=str(rel_path))
                info.size = len(content)
                info.mode = 0o755 if str(rel_path).endswith(".sh") else 0o644
                info.uid = info.gid = 1000
                tar.addfile(info, BytesIO(content))
        buf.seek(0)
        self._exec_raw(["mkdir", "-p", str(base)], timeout=30)
        # `docker cp` cannot write into a tmpfs mount, and /workspace is a tmpfs; stream the tar
        # through `tar -x` inside the container instead.
        result = _run_docker(
            ["exec", "-i", "-u", "1000:1000", self._container, "tar", "-xf", "-", "-C", str(base)],
            timeout=120,
            stdin=buf.getvalue(),
        )
        if result.returncode != 0:
            raise SandboxError(f"copy_in failed: {result.stderr.decode('utf-8', 'replace')}")

    def _exec_raw(self, argv: Sequence[str], *, timeout: float) -> subprocess.CompletedProcess[bytes]:
        return _run_docker(["exec", self._container, *[str(a) for a in argv]], timeout=timeout)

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
        tool = TOOL_PATHS.get(argv[0], argv[0])
        work = str(PurePosixPath("/workspace") / self._safe_rel(cwd))
        cap_bytes = (output_kb or self._spec.limits.output_kb) * 1024
        docker_args = ["exec", "-w", work, "-u", "1000:1000", "-i"]
        for key, value in {**self._spec.env_vars, **(env or {})}.items():
            if not looks_secret(key):
                docker_args += ["-e", f"{key}={value}"]
        for key, value in safe_environment().items():
            if key in {"HOME", "PATH"}:
                continue
            docker_args += ["-e", f"{key}={value}"]
        docker_args += ["-e", "HOME=/home/trove"]
        docker_args.append(self._container)
        # Enforce the wall clock inside the container too, so a hung exec cannot outlive it.
        docker_args += ["timeout", "-s", "KILL", f"{timeout_s + 1:.0f}", tool, *[str(a) for a in argv[1:]]]

        start = time.monotonic()
        try:
            proc = _run_docker(docker_args, timeout=timeout_s + 10, stdin=stdin)
            raw_out, raw_err, code = proc.stdout, proc.stderr, proc.returncode
        except subprocess.TimeoutExpired as exc:
            raw_out = bytes(exc.stdout or b"")
            raw_err = bytes(exc.stderr or b"")
            code = None
        duration = time.monotonic() - start
        # Distinguish TLE from MLE by the wall clock: `timeout` and a SIGKILLed OOM both surface as
        # 137, so elapsed time near the limit is the only reliable timeout signal.
        timed_out = code is None or (code == 137 and duration >= timeout_s)
        mem_exceeded = code == 137 and not timed_out
        truncated = len(raw_out) > cap_bytes or len(raw_err) > cap_bytes
        return ExecResult(
            exit_code=None if timed_out else code,
            stdout=raw_out[:cap_bytes],
            stderr=raw_err[:cap_bytes],
            duration_s=duration,
            timed_out=timed_out,
            memory_exceeded=mem_exceeded,
            output_truncated=truncated,
            argv=tuple(argv),
        )

    def copy_out(self, path: str) -> bytes:
        rel = self._safe_rel(path)
        # `docker cp` cannot read from a tmpfs mount, so stream the single file out with `cat`.
        result = _run_docker(
            ["exec", self._container, "cat", f"/workspace/{rel}"],
            timeout=120,
        )
        if result.returncode != 0:
            raise FileNotFoundError(path)
        return result.stdout

    def snapshot(self, under: str = ".", *, max_bytes: int = 64 * 1024 * 1024) -> dict[str, bytes]:
        rel = self._safe_rel(under)
        result = _run_docker(
            ["exec", self._container, "tar", "-cf", "-", "-C", "/workspace", str(rel)],
            timeout=120,
        )
        if result.returncode != 0:
            return {}
        files: dict[str, bytes] = {}
        total = 0
        with tarfile.open(fileobj=BytesIO(result.stdout), mode="r") as tar:
            for member in tar.getmembers():
                if not member.isfile():
                    continue
                extracted = tar.extractfile(member)
                if extracted is None:
                    continue
                data = extracted.read()
                total += len(data)
                if total > max_bytes:
                    break
                name = member.name
                if under != ".":
                    name = str(PurePosixPath(under) / name) if not name.startswith(str(rel)) else name
                files[name] = data
        return files

    def exists(self, path: str) -> bool:
        rel = self._safe_rel(path)
        return self._exec_raw(["test", "-e", f"/workspace/{rel}"], timeout=30).returncode == 0

    def delete(self, path: str) -> None:
        rel = self._safe_rel(path)
        self._exec_raw(["rm", "-rf", f"/workspace/{rel}"], timeout=30)

    def destroy(self) -> None:
        if self._destroyed:
            return
        self._destroyed = True
        _run_docker(["rm", "-f", self._container], timeout=60)


class DockerSandboxProvider:
    name = "docker"
    secure = True
    _base_built = False

    def available(self) -> tuple[bool, str]:
        tool = toolchain.find_docker()
        return (tool.path is not None), (tool.note or "Docker daemon reachable")

    def _runtime(self) -> str | None:
        return "runsc" if toolchain.docker_has_gvisor() else None

    def _ensure_base_image(self, spec: SandboxSpec) -> str:
        if spec.image:
            return spec.image
        if spec.dockerfile and spec.task_root is not None:
            tag = f"trove/task-{uuid.uuid4().hex[:12]}:latest"
            result = _run_docker(
                ["build", "-q", "-t", tag, "-f", str(spec.task_root / spec.dockerfile), str(spec.task_root)],
                timeout=900,
            )
            if result.returncode != 0:
                raise SandboxError(
                    f"docker build failed:\n{result.stderr.decode('utf-8', 'replace')[-2000:]}"
                )
            return tag
        if not DockerSandboxProvider._base_built:
            exists = _run_docker(["image", "inspect", BASE_IMAGE], timeout=30).returncode == 0
            if not exists:
                result = _run_docker(
                    ["build", "-q", "-t", BASE_IMAGE, "-"], timeout=1800, stdin=BASE_DOCKERFILE.encode()
                )
                if result.returncode != 0:
                    raise SandboxError(
                        f"base image build failed:\n{result.stderr.decode('utf-8', 'replace')[-2000:]}"
                    )
            DockerSandboxProvider._base_built = True
        return BASE_IMAGE

    def create(self, spec: SandboxSpec) -> Sandbox:
        image = self._ensure_base_image(spec)
        name = f"trove-{spec.label or 'task'}-{uuid.uuid4().hex[:10]}"
        runtime = self._runtime()
        limits = spec.limits
        args = [
            "run",
            "-d",
            "--name",
            name,
            "--label",
            "trove-sandbox=1",
            "--network",
            "bridge" if spec.network else "none",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--pids-limit",
            str(limits.pids),
            "--memory",
            f"{limits.memory_mb}m",
            "--memory-swap",
            f"{limits.memory_mb}m",
            "--cpus",
            "1",
            "--read-only",
            "--tmpfs",
            "/workspace:exec,size=512m,uid=1000,gid=1000",
            "--tmpfs",
            "/tmp:exec,size=256m",  # noqa: S108 - a tmpfs mount spec, not a host temp-file path
            "--tmpfs",
            "/home/trove:exec,size=64m,uid=1000,gid=1000",
            "-u",
            "1000:1000",
            "-w",
            "/workspace",
        ]
        if runtime:
            args += ["--runtime", runtime]
        if spec.local_setup is None and not spec.network:
            args += []
        args += [image, "sleep", str(int(limits.grader_timeout_s * 20) + 120)]
        result = _run_docker(args, timeout=120)
        if result.returncode != 0:
            raise SandboxError(f"docker run failed:\n{result.stderr.decode('utf-8', 'replace')[-2000:]}")
        sandbox = DockerSandbox(name, spec, runtime)
        if spec.local_setup and spec.task_root is not None:
            setup = spec.task_root / spec.local_setup
            if setup.is_file():
                sandbox.copy_in({"__setup.sh": setup.read_bytes().replace(b"\r\n", b"\n")})
                res = sandbox.exec(["bash", "__setup.sh"], timeout_s=min(limits.grader_timeout_s, 600))
                if not res.ok:
                    sandbox.destroy()
                    raise SandboxError(
                        f"environment setup failed:\n{res.stderr.decode('utf-8', 'replace')[-2000:]}"
                    )
        return sandbox

    def resolve_tool(self, name: str) -> str | None:
        return TOOL_PATHS.get(name, name)

    def notes(self) -> list[str]:
        runtime = self._runtime()
        base = ["docker sandbox: --network none, --cap-drop ALL, no-new-privileges, non-root, read-only root"]
        base.append(
            "gVisor (runsc) runtime active" if runtime else "gVisor not active (kernel-level isolation only)"
        )
        return base

    @staticmethod
    def gc() -> int:
        """Remove leftover Trove sandbox containers. Returns the number removed."""
        try:
            listing = _run_docker(["ps", "-aq", "--filter", "label=trove-sandbox=1"], timeout=30)
        except (OSError, subprocess.SubprocessError):
            return 0
        ids = listing.stdout.decode().split()
        if ids:
            _run_docker(["rm", "-f", *ids], timeout=120)
        return len(ids)

    @staticmethod
    def image_digest(image: str) -> str | None:
        try:
            result = _run_docker(["image", "inspect", "--format", "{{json .RepoDigests}}", image], timeout=30)
            if result.returncode == 0:
                digests = json.loads(result.stdout.decode() or "[]")
                return digests[0] if digests else None
        except (OSError, subprocess.SubprocessError, json.JSONDecodeError):
            pass
        return None
