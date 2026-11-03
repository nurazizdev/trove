"""Format adapters: turn a task folder, dataset or external record into canonical Tasks."""

from __future__ import annotations

from pathlib import Path

from trove_engine.model import Task
from trove_engine.plugins import available, load_adapter

FORMAT_ORDER = ("native", "swebench", "terminal", "cp", "verifiers")


def detect_format(path: Path) -> str:
    """The first adapter (in FORMAT_ORDER, then third-party ones) that recognizes `path`."""
    names = list(FORMAT_ORDER) + sorted(set(available("trove.adapters")) - set(FORMAT_ORDER))
    for name in names:
        try:
            adapter = load_adapter(name)
        except (ImportError, AttributeError, KeyError):
            continue
        try:
            if adapter.detect(path):
                return name
        except OSError:
            continue
    raise ValueError(f"no adapter recognizes {path} (formats: {', '.join(names)})")


def load_tasks(path: Path, fmt: str | None = None) -> tuple[str, list[Task]]:
    """Load every task under `path`. Returns (format name, tasks)."""
    name = fmt or detect_format(path)
    return name, load_adapter(name).load(path)
