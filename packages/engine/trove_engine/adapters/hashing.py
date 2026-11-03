"""Content hashing for tasks: sha256 over normalized contents, so certificates name exactly what
was tested. Text files are LF-normalized; benchmark metadata and Trove's own output are excluded."""

from __future__ import annotations

import hashlib
from collections.abc import Iterable
from pathlib import Path

EXCLUDED_NAMES = {
    "fixture.yaml",
    ".trove",
    "trove-report",
    "__pycache__",
    ".pytest_cache",
    ".git",
    "node_modules",
}
EXCLUDED_SUFFIXES = (".pyc", ".pyo")


def is_probably_text(data: bytes) -> bool:
    if b"\x00" in data[:8192]:
        return False
    try:
        data[:8192].decode("utf-8")
    except UnicodeDecodeError:
        return False
    return True


def normalize(data: bytes) -> bytes:
    """LF-normalize text so the hash is identical on Windows and Linux checkouts."""
    return data.replace(b"\r\n", b"\n") if is_probably_text(data) else data


def iter_task_files(root: Path) -> Iterable[Path]:
    for path in sorted(root.rglob("*")):
        rel_parts = path.relative_to(root).parts
        if any(part in EXCLUDED_NAMES for part in rel_parts):
            continue
        if path.is_file() and not path.is_symlink() and not path.name.endswith(EXCLUDED_SUFFIXES):
            yield path


def hash_files(files: dict[str, bytes]) -> str:
    digest = hashlib.sha256()
    for rel in sorted(files):
        content = normalize(files[rel])
        digest.update(rel.encode("utf-8") + b"\x00" + hashlib.sha256(content).digest())
    return "sha256:" + digest.hexdigest()


def hash_directory(root: Path) -> str:
    files = {p.relative_to(root).as_posix(): p.read_bytes() for p in iter_task_files(root)}
    return hash_files(files)
