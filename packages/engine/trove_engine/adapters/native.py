"""Loader for the native Trove task format (packages/engine/TASK_FORMAT.md)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, cast

import yaml

from trove_engine.adapters.hashing import hash_directory, normalize
from trove_engine.model import (
    Compare,
    EnvSpec,
    Family,
    Files,
    FunctionSpec,
    Grader,
    Limits,
    Perturbation,
    Program,
    RepoSpec,
    Reward,
    Solution,
    Task,
    TerminalSpec,
    TestCase,
)

TASK_FILE = "task.yaml"

DEFAULT_ENTRY = {
    "python": "solution.py",
    "cpp": "solution.cpp",
    "javascript": "solution.js",
    "typescript": "solution.ts",
    "bash": "solution.sh",
}

_TOP_KEYS = {
    "version",
    "id",
    "name",
    "family",
    "language",
    "statement",
    "limits",
    "env",
    "reference",
    "brute",
    "generator",
    "validator",
    "function",
    "grader",
    "repo",
    "terminal",
    "metadata",
}


class TaskFormatError(ValueError):
    """A task folder that does not follow the native format. The message names the file and key."""


def _require_mapping(value: Any, where: str) -> dict[str, Any]:
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise TaskFormatError(f"{where} must be a mapping")
    return cast(dict[str, Any], value)


def read_tree(root: Path, rel: str | None) -> Files:
    """Read every file under root/rel into a Files mapping (paths relative to root/rel)."""
    if not rel:
        return {}
    base = root / rel
    if base.is_file():
        return {base.name: normalize(base.read_bytes())}
    if not base.is_dir():
        return {}
    files: Files = {}
    for path in sorted(base.rglob("*")):
        if path.is_file() and not path.is_symlink() and "__pycache__" not in path.parts:
            files[path.relative_to(base).as_posix()] = normalize(path.read_bytes())
    return files


def _program(root: Path, spec: Any, where: str, language: str) -> Program | None:
    if spec is None:
        return None
    if isinstance(spec, str):  # shorthand: a single file path
        path = Path(spec)
        spec = {"path": path.parent.as_posix() or ".", "entry": path.name}
    data = _require_mapping(spec, where)
    rel = str(data.get("path", "."))
    entry = data.get("entry")
    files = read_tree(root, rel)
    if not files:
        raise TaskFormatError(f"{where}: no files under {rel!r}")
    if entry is None:
        candidates = [f for f in files if f.endswith((".py", ".cpp", ".js", ".ts", ".sh"))]
        if len(candidates) != 1:
            raise TaskFormatError(f"{where}: set 'entry' (found {sorted(files)})")
        entry = candidates[0]
    if entry not in files:
        raise TaskFormatError(f"{where}: entry {entry!r} not found under {rel!r}")
    lang = str(data.get("language") or _language_of(entry) or language)
    args = tuple(str(a) for a in data.get("args", ()))
    return Program(language=lang, files=files, entry=str(entry), args=args)


def _language_of(filename: str) -> str | None:
    return {
        ".py": "python",
        ".cpp": "cpp",
        ".cc": "cpp",
        ".js": "javascript",
        ".mjs": "javascript",
        ".ts": "typescript",
        ".sh": "bash",
    }.get(Path(filename).suffix)


def _solution(root: Path, spec: Any, where: str, family: Family, language: str) -> Solution:
    data = _require_mapping(spec, where)
    rel = str(data.get("path", "reference" if where == "reference" else where))
    files = read_tree(root, rel)
    if not files:
        raise TaskFormatError(f"{where}: no files under {rel!r}")
    if family == "repo":
        entry = str(data.get("entry", "gold.patch"))
        kind = "patch"
    elif family == "terminal":
        entry = str(data.get("entry", "solution.sh"))
        kind = "script"
    else:
        entry = str(data.get("entry", DEFAULT_ENTRY.get(language, "solution.py")))
        kind = "files"
    if entry not in files:
        raise TaskFormatError(f"{where}: entry {entry!r} not found under {rel!r} (files: {sorted(files)})")
    expected = str(data.get("expected_verdict", "AC")).upper()
    if expected not in {"AC", "TLE", "WA", "RE", "MLE"}:
        raise TaskFormatError(f"{where}.expected_verdict must be AC or TLE (got {expected!r})")
    return Solution(kind=kind, language=language, files=files, entry=entry, expected_verdict=expected)


def _load_tests(root: Path, grader: dict[str, Any], family: Family) -> tuple[TestCase, ...]:
    rel = str(grader.get("tests", "grader/tests"))
    base = root / rel
    if not base.is_dir():
        raise TaskFormatError(f"grader.tests: folder {rel!r} not found")
    samples = {str(s) for s in grader.get("samples", []) or []}
    visible = {str(s) for s in grader.get("visible", []) or []}
    tests: list[TestCase] = []
    if family == "function":
        for path in sorted(base.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                raise TaskFormatError(f"{rel}/{path.name}: invalid JSON ({exc})") from exc
            if not isinstance(data, dict) or "args" not in data:
                raise TaskFormatError(f"{rel}/{path.name}: expected an object with 'args'")
            obj = cast(dict[str, Any], data)
            call = {"args": obj["args"], "kwargs": obj.get("kwargs", {})}
            expected = obj.get("expected", None)
            has_expected = "expected" in obj
            tid = path.stem
            tests.append(
                TestCase(
                    id=tid,
                    input=canonical_json(call),
                    expected=canonical_json(expected) if has_expected else None,
                    sample=tid in samples,
                    visible=tid in visible,
                )
            )
    else:
        for path in sorted(base.glob("*.in")):
            tid = path.stem
            out = path.with_suffix(".out")
            if not out.exists():
                out = path.with_suffix(".ans")
            tests.append(
                TestCase(
                    id=tid,
                    input=normalize(path.read_bytes()),
                    expected=normalize(out.read_bytes()) if out.exists() else None,
                    sample=tid in samples,
                    visible=tid in visible,
                )
            )
    if not tests:
        raise TaskFormatError(f"grader.tests: no tests found in {rel!r}")
    unknown = (samples | visible) - {t.id for t in tests}
    if unknown:
        raise TaskFormatError(f"grader.samples/visible name unknown test ids: {sorted(unknown)}")
    return tuple(tests)


def canonical_json(value: Any) -> bytes:
    """Canonical JSON used for function-family inputs and outputs (sorted keys, no spaces)."""
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def _grader(root: Path, raw: Any, family: Family, language: str) -> Grader:
    data = _require_mapping(raw, "grader")
    kind = str(data.get("kind", "tests"))
    if kind not in {"tests", "command"}:
        raise TaskFormatError("grader.kind must be 'tests' or 'command'")
    reward_raw = _require_mapping(data.get("reward"), "grader.reward")
    rule = str(reward_raw.get("rule", "exit_code"))
    if rule not in {"exit_code", "regex", "junit"}:
        raise TaskFormatError("grader.reward.rule must be exit_code, regex or junit")
    streams = str(reward_raw.get("streams", "stdout"))
    if streams not in {"stdout", "stderr", "both"}:
        raise TaskFormatError("grader.reward.streams must be stdout, stderr or both")
    if rule == "regex" and not reward_raw.get("pattern"):
        raise TaskFormatError("grader.reward.pattern is required for rule: regex")
    reward = Reward(
        rule=cast(Any, rule),
        pattern=cast(str | None, reward_raw.get("pattern")),
        streams=cast(Any, streams),
    )
    compare_default = "json" if family == "function" else "tokens"
    compare = str(data.get("compare", compare_default))
    if compare not in {"exact", "lines", "tokens", "float", "json"}:
        raise TaskFormatError("grader.compare must be exact, lines, tokens, float or json")
    checker = _program(root, data.get("checker"), "grader.checker", language) if data.get("checker") else None
    if kind == "tests":
        if family in {"repo", "terminal"}:
            raise TaskFormatError(f"grader.kind: tests is not available for the {family} family")
        tests = _load_tests(root, data, family)
        return Grader(
            kind="tests",
            tests=tests,
            compare=cast(Compare, compare),
            float_tolerance=float(data.get("float_tolerance", 1e-6)),
            checker=checker,
            reward=reward,
        )
    command = data.get("command")
    if not command or not isinstance(command, list):
        raise TaskFormatError("grader.command must be a non-empty list for kind: command")
    files_rel = str(data.get("files", "grader"))
    files = read_tree(root, files_rel)
    if not files:
        raise TaskFormatError(f"grader.files: no files under {files_rel!r}")
    # Data-driven tests may also exist for command graders (used by the oracle and the fixer).
    tests = _load_tests(root, data, family) if data.get("tests") else ()
    return Grader(
        kind="command",
        tests=tests,
        compare=cast(Compare, compare),
        float_tolerance=float(data.get("float_tolerance", 1e-6)),
        checker=checker,
        files=files,
        mount=str(data.get("mount", ".")).strip("/") or ".",
        command=tuple(str(c) for c in cast(list[Any], command)),
        present_during_solve=bool(data.get("present_during_solve", False)),
        refresh=bool(data.get("refresh", True)),
        reward=reward,
        junit=bool(data.get("junit", False)),
    )


def _default_program_spec(root: Path, declared: Any, folder: str, entry: str) -> Any:
    """Use an explicit program spec if given, else auto-detect `<folder>/<entry>`."""
    if declared is not None:
        return declared
    if (root / folder / entry).is_file():
        return {"path": folder, "entry": entry}
    return None


def load_task(root: Path, *, id_prefix: str = "") -> Task:
    root = root.resolve()
    task_file = root / TASK_FILE
    if not task_file.is_file():
        raise TaskFormatError(f"{root}: missing {TASK_FILE}")
    try:
        raw = yaml.safe_load(task_file.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise TaskFormatError(f"{task_file}: invalid YAML ({exc})") from exc
    data = _require_mapping(raw, TASK_FILE)
    unknown = set(data) - _TOP_KEYS
    if unknown:
        raise TaskFormatError(f"{task_file}: unknown keys {sorted(unknown)}")
    family = str(data.get("family", ""))
    if family not in {"io", "function", "repo", "terminal"}:
        raise TaskFormatError(f"{task_file}: family must be io, function, repo or terminal")
    fam = cast(Family, family)
    language = str(data.get("language", "bash" if fam == "terminal" else "python"))

    statement_rel = str(data.get("statement", "statement.md"))
    statement_path = root / statement_rel
    statement = statement_path.read_text(encoding="utf-8") if statement_path.is_file() else ""

    limits_raw = _require_mapping(data.get("limits"), "limits")
    limits = Limits(
        time_s=float(limits_raw.get("time_s", 2.0)),
        memory_mb=int(limits_raw.get("memory_mb", 256)),
        output_kb=int(limits_raw.get("output_kb", 1024)),
        grader_timeout_s=float(limits_raw.get("grader_timeout_s", 120.0)),
        pids=int(limits_raw.get("pids", 64)),
    )

    env_raw = _require_mapping(data.get("env"), "env")
    dockerfile = env_raw.get("dockerfile", "env/Dockerfile" if (root / "env/Dockerfile").is_file() else None)
    local_setup = env_raw.get("local_setup", "env/setup.sh" if (root / "env/setup.sh").is_file() else None)
    env_files_rel = env_raw.get("files", "env/files" if (root / "env/files").is_dir() else None)
    env = EnvSpec(
        dockerfile=cast(str | None, dockerfile),
        image=cast(str | None, env_raw.get("image")),
        local_setup=cast(str | None, local_setup),
        files=read_tree(root, cast(str | None, env_files_rel)),
        network=bool(env_raw.get("network", False)),
        env_vars={str(k): str(v) for k, v in _require_mapping(env_raw.get("vars"), "env.vars").items()},
    )

    reference = _solution(root, data.get("reference"), "reference", fam, language)
    # brute/, gen/ and validate/ are optional: auto-detected from their default folders when the
    # task.yaml does not mention them (they may also be declared explicitly to override).
    brute_spec = data.get("brute") or ({"path": "brute"} if (root / "brute").is_dir() else None)
    brute = _solution(root, brute_spec, "brute", fam, language) if brute_spec else None
    generator = _program(
        root, _default_program_spec(root, data.get("generator"), "gen", "gen.py"), "generator", language
    )
    validator = _program(
        root,
        _default_program_spec(root, data.get("validator"), "validate", "validate.py"),
        "validator",
        language,
    )
    grader = _grader(root, data.get("grader"), fam, language)

    function = None
    if fam == "function":
        fn = _require_mapping(data.get("function"), "function")
        if not fn.get("name"):
            raise TaskFormatError("function.name is required for the function family")
        function = FunctionSpec(
            name=str(fn["name"]),
            module=str(fn.get("module", Path(reference.entry or "solution.py").stem)),
            signature=cast(str | None, fn.get("signature")),
        )

    repo = None
    if fam == "repo":
        rp = _require_mapping(data.get("repo"), "repo")
        test_patch_rel = rp.get("test_patch")
        test_patch = None
        if test_patch_rel:
            tp = root / str(test_patch_rel)
            if not tp.is_file():
                raise TaskFormatError(f"repo.test_patch: {test_patch_rel!r} not found")
            test_patch = normalize(tp.read_bytes())
        repo = RepoSpec(
            base_commit=cast(str | None, rp.get("base_commit")),
            fail_to_pass=tuple(str(t) for t in rp.get("fail_to_pass", []) or []),
            pass_to_pass=tuple(str(t) for t in rp.get("pass_to_pass", []) or []),
            test_patch=test_patch,
            oracle_tests=read_tree(root, cast(str | None, rp.get("oracle_tests"))),
        )

    terminal = None
    if fam == "terminal":
        tm = _require_mapping(data.get("terminal"), "terminal")
        perturb: list[Perturbation] = []
        for i, item in enumerate(tm.get("perturb", []) or []):
            entry = _require_mapping(item, f"terminal.perturb[{i}]")
            gen = _program(root, entry.get("generator"), f"terminal.perturb[{i}].generator", "python")
            if gen is None or not entry.get("path"):
                raise TaskFormatError(f"terminal.perturb[{i}] needs path and generator")
            perturb.append(Perturbation(path=str(entry["path"]), generator=gen))
        terminal = TerminalSpec(
            perturb=tuple(perturb), compare_paths=tuple(str(p) for p in tm.get("compare", []) or [])
        )

    task_id = str(data.get("id") or root.name)
    if id_prefix:
        task_id = f"{id_prefix}/{task_id}"
    metadata = dict(_require_mapping(data.get("metadata"), "metadata"))
    if data.get("name"):
        metadata["name"] = str(data["name"])
    return Task(
        id=task_id,
        family=fam,
        language=language,
        statement=statement,
        env=env,
        reference=reference,
        grader=grader,
        limits=limits,
        brute=brute,
        generator=generator,
        validator=validator,
        function=function,
        repo=repo,
        terminal=terminal,
        metadata=metadata,
        content_hash=hash_directory(root),
        root=root,
        source_format="native",
    )


class NativeAdapter:
    name = "native"

    def detect(self, path: Path) -> bool:
        if path.is_file():
            return path.name == TASK_FILE
        return (path / TASK_FILE).is_file() or any(path.rglob(TASK_FILE))

    def load(self, path: Path) -> list[Task]:
        path = path.resolve()
        if path.is_file():
            path = path.parent
        if (path / TASK_FILE).is_file():
            return [load_task(path)]
        tasks: list[Task] = []
        for task_file in sorted(path.rglob(TASK_FILE)):
            folder = task_file.parent
            if any(part in {"node_modules", ".trove", "trove-report"} for part in folder.parts):
                continue
            rel_parent = folder.parent.relative_to(path).as_posix()
            tasks.append(load_task(folder, id_prefix="" if rel_parent == "." else rel_parent))
        return tasks
