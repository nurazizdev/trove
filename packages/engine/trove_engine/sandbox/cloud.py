"""The `cloud` sandbox provider (E2B).

Experimental: untested until credentials exist. Implemented behind the same interface and activated
by E2B_API_KEY. E2B was chosen over Modal because its Sandbox gives a direct per-sandbox filesystem
and command API (`commands.run`, `files.write/read`) that maps cleanly onto this interface, whereas
Modal is oriented around deploying functions; see docs/DECISIONS.md.
"""

from __future__ import annotations

from trove_engine.config import Settings
from trove_engine.sandbox.base import Sandbox, SandboxError, SandboxSpec


class E2BSandboxProvider:
    name = "cloud"
    secure = True

    def available(self) -> tuple[bool, str]:
        if not Settings.e2b_api_key():
            return False, "E2B_API_KEY is not set"
        import importlib.util

        if importlib.util.find_spec("e2b") is None:
            return False, "the 'e2b' extra is not installed (pip install 'trove-integrity[e2b]')"
        return True, "E2B cloud sandbox (experimental: untested until credentials exist)"

    def create(self, spec: SandboxSpec) -> Sandbox:
        raise SandboxError(
            "the E2B cloud sandbox is experimental and untested until credentials exist; "
            "set E2B_API_KEY and install the 'e2b' extra, then implement E2BSandbox.create"
        )

    def resolve_tool(self, name: str) -> str | None:
        return {"python": "python3", "c++": "g++"}.get(name, name)

    def notes(self) -> list[str]:
        return ["cloud sandbox (E2B) is experimental and untested until credentials exist"]
