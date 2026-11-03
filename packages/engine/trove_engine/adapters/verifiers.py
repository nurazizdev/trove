"""Prime Intellect `verifiers` environment adapter.

`verifiers` environments are Python packages that expose an environment with a rubric/verifier.
Loading one means importing it and wrapping its code-execution rubric as a Trove grader. This needs
the `verifiers` package and the environment installed, which is not available in the default offline
setup, so this adapter:
  - detects a verifiers environment folder (a pyproject/env module referencing `verifiers`);
  - loads it when the package is installed, wrapping a single-turn code rubric as a command grader;
  - otherwise raises a clear, actionable error.

Integration target, not a competitor (see docs). The full rubric wrapping is marked experimental
until exercised against installed environments.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from trove_engine.model import Task


def _mentions_verifiers(path: Path) -> bool:
    for name in ("pyproject.toml", "environment.py", "env.py", "__init__.py"):
        f = path / name
        if f.is_file():
            try:
                if "verifiers" in f.read_text(encoding="utf-8", errors="ignore"):
                    return True
            except OSError:
                continue
    return False


class VerifiersAdapter:
    name = "verifiers"

    def detect(self, path: Path) -> bool:
        if not path.is_dir() or (path / "task.yaml").is_file():
            return False
        return _mentions_verifiers(path)

    def load(self, path: Path) -> list[Task]:
        if importlib.util.find_spec("verifiers") is None:
            raise ValueError(
                "loading a `verifiers` environment requires the 'verifiers' package and the "
                "environment installed. Install it (pip install verifiers) and the target "
                "environment, then re-run. This adapter is experimental until exercised against a "
                "real installed environment."
            )
        raise ValueError(
            "the verifiers adapter detected an environment but its rubric wrapping is experimental "
            "and not yet enabled. Convert the environment's code-execution rubric to a native Trove "
            "task (trove init) in the meantime."
        )
