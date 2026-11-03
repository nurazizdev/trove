"""Competitive-programming format adapter.

Loads a problem folder with a statement and input/output test pairs, in the common layouts used by
open datasets and online judges:
  <problem>/
    statement.{md,txt}        (optional)
    solution.{py,cpp,...}     the reference (or reference.*, gold.*)
    tests/  (or data/)        <id>.in + <id>.out   (or input*/output*, *.in/*.ans)
    checker.{py,cpp}          (optional; testlib-style: checker <input> <output> <answer>)
    gen.py, validate.py       (optional)
    incorrect/                (optional) known-wrong human solutions -> extra candidates / recall

CodeContests- and TACO/APPS-style JSON records are also accepted via `load_record` (a dict with
`solution`, `tests` and optionally `incorrect_solutions`), which the dataset importers call.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from trove_engine.adapters.hashing import hash_files, normalize
from trove_engine.model import (
    EnvSpec,
    Grader,
    Limits,
    Solution,
    Task,
    TestCase,
)

_STATEMENT_NAMES = ("statement.md", "statement.txt", "problem.md", "problem.txt", "description.txt")
_REF_STEMS = ("solution", "reference", "gold", "ref", "correct")
_LANG_BY_SUFFIX = {".py": "python", ".cpp": "cpp", ".cc": "cpp", ".js": "javascript", ".ts": "typescript"}
_TESTS_DIRS = ("tests", "data", "testcases", "test")


def _find_reference(root: Path) -> tuple[str, str, bytes] | None:
    for suffix, lang in _LANG_BY_SUFFIX.items():
        for stem in _REF_STEMS:
            candidate = root / f"{stem}{suffix}"
            if candidate.is_file():
                return lang, candidate.name, normalize(candidate.read_bytes())
    # Any single source file at the top level.
    sources = [p for p in root.iterdir() if p.is_file() and p.suffix in _LANG_BY_SUFFIX]
    if len(sources) == 1:
        return _LANG_BY_SUFFIX[sources[0].suffix], sources[0].name, normalize(sources[0].read_bytes())
    return None


def _tests_dir(root: Path) -> Path | None:
    for name in _TESTS_DIRS:
        if (root / name).is_dir():
            return root / name
    # Tests directly in the root (a.in/a.out).
    if any(root.glob("*.in")):
        return root
    return None


def _load_pairs(tests_dir: Path) -> list[TestCase]:
    pairs: dict[str, dict[str, bytes]] = {}
    for path in sorted(tests_dir.rglob("*")):
        if not path.is_file():
            continue
        stem, suffix = path.stem, path.suffix.lower()
        if suffix == ".in":
            pairs.setdefault(stem, {})["in"] = normalize(path.read_bytes())
        elif suffix in {".out", ".ans", ".expected"}:
            pairs.setdefault(stem, {})["out"] = normalize(path.read_bytes())
    tests: list[TestCase] = []
    for i, (stem, files) in enumerate(sorted(pairs.items())):
        if "in" not in files:
            continue
        tests.append(
            TestCase(
                id=stem or f"t{i}",
                input=files["in"],
                expected=files.get("out"),
                sample=(i < 1),  # treat the first as the visible sample (conservative)
                source="official",
            )
        )
    return tests


def _detect_checker(root: Path) -> tuple[str, str, bytes] | None:
    for suffix, lang in _LANG_BY_SUFFIX.items():
        candidate = root / f"checker{suffix}"
        if candidate.is_file():
            return lang, candidate.name, normalize(candidate.read_bytes())
    return None


class CompetitiveProgrammingAdapter:
    name = "cp"

    def detect(self, path: Path) -> bool:
        if path.is_file():
            return False
        if not path.is_dir():
            return False
        if (path / "task.yaml").is_file():
            return False  # that's the native format
        has_ref = _find_reference(path) is not None
        has_tests = _tests_dir(path) is not None
        return has_ref and has_tests

    def load(self, path: Path) -> list[Task]:
        path = path.resolve()
        if self.detect(path):
            return [self._load_one(path)]
        # A folder of problems.
        tasks: list[Task] = []
        for child in sorted(p for p in path.iterdir() if p.is_dir()):
            if self.detect(child):
                tasks.append(self._load_one(child))
        if not tasks:
            raise ValueError(f"no competitive-programming problems found under {path}")
        return tasks

    def _load_one(self, root: Path) -> Task:
        ref = _find_reference(root)
        if ref is None:
            raise ValueError(f"{root}: no reference solution found")
        lang, entry, content = ref
        tests_dir = _tests_dir(root)
        if tests_dir is None:
            raise ValueError(f"{root}: no tests found")
        tests = _load_pairs(tests_dir)
        if not tests:
            raise ValueError(f"{root}: no input/output pairs found")
        statement = ""
        for name in _STATEMENT_NAMES:
            if (root / name).is_file():
                statement = (root / name).read_text(encoding="utf-8", errors="replace")
                break
        checker = _detect_checker(root)
        checker_program = None
        if checker is not None:
            from trove_engine.model import Program

            clang, cname, ccontent = checker
            checker_program = Program(language=clang, files={cname: ccontent}, entry=cname)
        grader = Grader(kind="tests", tests=tuple(tests), compare="tokens", checker=checker_program)
        reference = Solution(kind="files", language=lang, files={entry: content}, entry=entry)

        files_for_hash = {entry: content, **{f"tests/{t.id}.in": t.input for t in tests}}
        task = Task(
            id=root.name,
            family="io",
            language=lang,
            statement=statement,
            env=EnvSpec(),
            reference=reference,
            grader=grader,
            limits=Limits(),
            content_hash=hash_files(files_for_hash),
            root=root,
            source_format="cp",
            metadata={"name": root.name},
        )
        return task


def load_record(record: dict[str, Any], *, task_id: str, language: str = "python") -> Task:
    """Load a CodeContests/TACO-style JSON record into a canonical Task.

    Expected keys: `statement` (str), `solution` (str source), `tests` (list of {input, output}),
    optional `incorrect_solutions` (list of source strings, recorded in metadata for recall).
    """
    entry = {"python": "solution.py", "cpp": "solution.cpp"}.get(language, "solution.py")
    tests = tuple(
        TestCase(id=f"t{i}", input=_b(t["input"]), expected=_b(t.get("output")), source="official")
        for i, t in enumerate(record.get("tests", []))
        if t.get("input") is not None
    )
    reference = Solution(kind="files", language=language, files={entry: _b(record["solution"])}, entry=entry)
    grader = Grader(kind="tests", tests=tests, compare="tokens")
    files_for_hash = {entry: _b(record["solution"]), **{f"tests/{t.id}.in": t.input for t in tests}}
    return Task(
        id=task_id,
        family="io",
        language=language,
        statement=str(record.get("statement", "")),
        env=EnvSpec(),
        reference=reference,
        grader=grader,
        content_hash=hash_files(files_for_hash),
        source_format="cp",
        metadata={"name": task_id, "incorrect_solutions": record.get("incorrect_solutions", [])},
    )


def _b(value: Any) -> bytes:
    if value is None:
        return b""
    if isinstance(value, bytes):
        return normalize(value)
    return normalize(str(value).encode("utf-8"))
