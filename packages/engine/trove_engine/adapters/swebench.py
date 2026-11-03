"""SWE-bench-style repo-task adapter.

Loads an instance from a JSON record (one object, or a `.jsonl` / list of them) with the SWE-bench
fields, or from a folder containing `instance.json` plus optional local files:
  repo, base_commit, problem_statement, patch (gold), test_patch, FAIL_TO_PASS, PASS_TO_PASS,
  environment_setup_commit, version.

The canonical task builds the workspace by cloning `repo` at `base_commit` (a generated setup.sh),
applying the test patch, and running the FAIL_TO_PASS + PASS_TO_PASS tests. The gold patch is the
reference solution. Cloning needs network at setup time, so these run under Docker or
`--unsafe-local`; the adapter records what it needs. A stronger hidden oracle suite can be supplied
in `oracle/` for differential verification.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from trove_engine.adapters.hashing import hash_files
from trove_engine.model import EnvSpec, Grader, Limits, RepoSpec, Reward, Solution, Task

_SETUP_TEMPLATE = """#!/usr/bin/env bash
set -euo pipefail
git clone {repo_url} repo
cd repo
git checkout {base_commit}
{extra_setup}
"""


def _record_to_task(record: dict[str, Any], *, task_id: str | None = None) -> Task:
    instance_id = str(record.get("instance_id") or task_id or record.get("repo", "repo")).replace("/", "__")
    repo = str(record.get("repo", ""))
    base_commit = str(record.get("base_commit", ""))
    gold_patch = str(record.get("patch", ""))
    test_patch = str(record.get("test_patch", ""))
    fail_to_pass = _as_list(record.get("FAIL_TO_PASS"))
    pass_to_pass = _as_list(record.get("PASS_TO_PASS"))
    statement = str(record.get("problem_statement", ""))
    version = str(record.get("version", ""))

    repo_url = repo if repo.startswith("http") else f"https://github.com/{repo}.git"
    extra = str(record.get("environment_setup_commit", ""))
    setup = _SETUP_TEMPLATE.format(
        repo_url=repo_url,
        base_commit=base_commit or "HEAD",
        extra_setup=f"git checkout {extra} 2>/dev/null || true" if extra else "",
    )
    env = EnvSpec(local_setup="env/setup.sh", network=True)
    # The gold patch is the reference "solution" (applied with git apply by the runner).
    reference = Solution(
        kind="patch",
        language=str(record.get("language", "python")),
        files={"gold.patch": gold_patch.encode()},
        entry="gold.patch",
    )
    # Grading command: apply the test patch, then run the target tests with pytest.
    targets = " ".join(fail_to_pass + pass_to_pass) or ""
    command = ("bash", "-c", f"cd repo && python -m pytest -q {targets}".strip())
    grader = Grader(
        kind="command",
        files={"env/setup.sh": setup.encode()},
        mount=".",
        command=command,
        present_during_solve=True,
        refresh=False,
        reward=Reward(rule="exit_code"),
        junit=True,
    )
    repo_spec = RepoSpec(
        base_commit=base_commit or None,
        fail_to_pass=tuple(fail_to_pass),
        pass_to_pass=tuple(pass_to_pass),
        test_patch=test_patch.encode() if test_patch else None,
    )
    files_for_hash = {
        "gold.patch": gold_patch.encode(),
        "test.patch": test_patch.encode(),
        "statement": statement.encode(),
    }
    return Task(
        id=instance_id,
        family="repo",
        language=str(record.get("language", "python")),
        statement=statement,
        env=env,
        reference=reference,
        grader=grader,
        limits=Limits(grader_timeout_s=900),
        repo=repo_spec,
        content_hash=hash_files(files_for_hash),
        source_format="swebench",
        metadata={"name": instance_id, "repo": repo, "version": version},
    )


def _as_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            if isinstance(parsed, list):
                return [str(x) for x in parsed]
        except json.JSONDecodeError:
            return [v for v in value.split() if v]
    if isinstance(value, list):
        return [str(x) for x in value]
    return []


class SweBenchAdapter:
    name = "swebench"

    def detect(self, path: Path) -> bool:
        if path.is_file():
            return path.suffix in {".jsonl"} or (path.suffix == ".json" and self._looks_like_instance(path))
        if path.is_dir():
            return (path / "instance.json").is_file()
        return False

    def _looks_like_instance(self, path: Path) -> bool:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return False
        records = data if isinstance(data, list) else [data]
        return (
            bool(records)
            and isinstance(records[0], dict)
            and "base_commit" in records[0]
            and "patch" in records[0]
        )

    def load(self, path: Path) -> list[Task]:
        path = path.resolve()
        if path.is_dir():
            inst = path / "instance.json"
            if inst.is_file():
                record = json.loads(inst.read_text(encoding="utf-8"))
                return [_record_to_task(record, task_id=path.name)]
            raise ValueError(f"{path}: no instance.json")
        text = path.read_text(encoding="utf-8")
        if path.suffix == ".jsonl":
            return [_record_to_task(json.loads(line)) for line in text.splitlines() if line.strip()]
        data = json.loads(text)
        records = data if isinstance(data, list) else [data]
        return [_record_to_task(r) for r in records]
