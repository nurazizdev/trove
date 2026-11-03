"""Choose a sandbox provider and explain the choice (used by `trove check` and `trove doctor`)."""

from __future__ import annotations

from dataclasses import dataclass

from trove_engine import toolchain
from trove_engine.config import Settings

LOCAL_WARNING = (
    "local development mode: plain subprocesses in temp directories. This is NOT a security "
    "boundary and network isolation is not enforced."
)


@dataclass(frozen=True)
class Selection:
    provider: str  # "docker" | "local" | "cloud"
    secure: bool
    reason: str


def explain_selection(settings: Settings, requested: str | None = None) -> Selection:
    """Resolve the provider: an explicit request wins, then TROVE_SANDBOX, then auto-detection."""
    choice = requested or settings.sandbox_override
    docker = toolchain.find_docker()
    if choice == "cloud":
        if settings.e2b_configured:
            return Selection(
                "cloud", True, "E2B cloud sandbox (experimental: untested until credentials exist)"
            )
        return Selection("cloud", False, "cloud requested but E2B_API_KEY is not set")
    if choice == "docker" or (choice is None and docker.available):
        if docker.available:
            runtime = " with gVisor (runsc)" if toolchain.docker_has_gvisor() else ""
            return Selection(
                "docker",
                True,
                f"Docker {docker.version}{runtime}: --network none, cap-drop ALL, no-new-privileges, "
                "non-root, CPU/memory/pids limits",
            )
        return Selection("docker", False, f"docker requested but unavailable ({docker.note})")
    return Selection(
        "local",
        False,
        f"{LOCAL_WARNING} Only the bundled examples/ run without --unsafe-local."
        + ("" if choice == "local" else " Install Docker to enable the secure sandbox."),
    )
