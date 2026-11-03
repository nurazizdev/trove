"""Guards for running task code outside a real security boundary."""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path


@cache
def examples_root() -> Path | None:
    """The repository's bundled examples folder (TROVE_EXAMPLES_DIR overrides)."""
    override = os.environ.get("TROVE_EXAMPLES_DIR", "").strip()
    if override:
        return Path(override).resolve()
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "examples").is_dir() and (parent / "packages" / "engine").is_dir():
            return (parent / "examples").resolve()
    return None


def is_bundled_example(path: Path | None) -> bool:
    """True when `path` is inside the bundled examples/ folder (reviewed, first-party tasks)."""
    if path is None:
        return False
    root = examples_root()
    return root is not None and path.resolve().is_relative_to(root)


LOCAL_MODE_BANNER = (
    "WARNING: local sandbox mode runs task code as plain subprocesses on this machine. It is NOT a "
    "security boundary and network access is not blocked. Use it only for code you trust."
)
