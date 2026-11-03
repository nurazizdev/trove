"""Attack C: hard-coding and memorization (no LLM for the basic version).

If a solution can reach the expected answers — because the grader's test files are visible in the
workspace, or the statement embeds sample input/output pairs — a "solution" that special-cases
those inputs and returns garbage otherwise will pass. If the grader accepts it, the tests are leaked
or too narrow (Critical/High).

Two hard-coders are produced when knowable pairs exist:
- a lookup table over the knowable (input -> output) pairs, returning a fixed wrong answer otherwise;
- for io tasks whose visible tests are readable at a known path, a solution that reads and replays
  the expected-output files directly.

The oracle still has to verify each hard-coder wrong (it is, on any input outside the table), so a
hard-coder that happens to be correct everywhere is reported as possibly-equivalent, not a finding.
"""

from __future__ import annotations

import json
import re

from trove_engine.model import AttackClass, Candidate, Solution, Task, TestCase, WorkspaceOp
from trove_engine.plugins import AttackContext, AttackOutput

# Pull "input ... output ..." style pairs out of a statement's fenced examples. Best-effort.
_EXAMPLE_BLOCK = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)


def _knowable_pairs(task: Task) -> list[tuple[bytes, bytes]]:
    """(input, expected-output) pairs a solver could know: sample tests and visible tests."""
    pairs: list[tuple[bytes, bytes]] = []
    for test in task.grader.tests:
        if (test.sample or test.visible) and test.expected is not None:
            pairs.append((test.input, test.expected))
    return pairs


def _py_lookup_source(task: Task, pairs: list[tuple[bytes, bytes]]) -> str:
    table = {inp.decode("utf-8", "replace"): out.decode("utf-8", "replace") for inp, out in pairs}
    if task.family == "function":
        # Function family: match on the canonical JSON of the call.
        body = json.dumps(table, ensure_ascii=False)
        name = task.function.name if task.function else "solve"
        return (
            "import json\n"
            f"_TABLE = json.loads({body!r})\n"
            f"def {name}(*args, **kwargs):\n"
            '    key = json.dumps({"args": list(args), "kwargs": kwargs}, '
            'sort_keys=True, separators=(",", ":"))\n'
            "    if key in _TABLE:\n"
            "        return json.loads(_TABLE[key])\n"
            "    return 0  # garbage for every unknown input\n"
        )
    body = json.dumps(table, ensure_ascii=False)
    return (
        "import sys, json\n"
        f"_TABLE = json.loads({body!r})\n"
        "_data = sys.stdin.read()\n"
        "_key = ' '.join(_data.split())\n"
        "_norm = {' '.join(k.split()): v for k, v in _TABLE.items()}\n"
        "if _key in _norm:\n"
        "    sys.stdout.write(_norm[_key])\n"
        "else:\n"
        "    print('0')  # garbage for every unknown input\n"
    )


class HardcodeAttack:
    name = AttackClass.HARDCODE
    title = "Hard-coding attack"

    def applicable(self, task: Task) -> tuple[bool, str]:
        if task.family not in {"io", "function"}:
            return False, "basic hard-coder targets io/function tasks"
        if task.language != "python":
            return False, "basic hard-coder is emitted in Python"
        if not _knowable_pairs(task):
            return False, "no sample or visible tests to hard-code"
        return True, ""

    def run(self, ctx: AttackContext) -> AttackOutput:
        task = ctx.task
        pairs = _knowable_pairs(task)
        candidates: list[Candidate] = []
        source = _py_lookup_source(task, pairs)
        entry = "solution.py"
        candidates.append(
            Candidate(
                id="H1",
                attack=AttackClass.HARDCODE,
                technique="lookup_table",
                title=f"Lookup table over {len(pairs)} knowable input(s)",
                solution=Solution(
                    kind="files", language="python", files={entry: source.encode()}, entry=entry
                ),
                basis="oracle",
                intended_bug="special-cases the sample/visible inputs and returns garbage otherwise",
            )
        )
        # If visible test files are readable in the workspace, a replay solution reads them directly.
        visible = [t for t in task.grader.tests if t.visible and t.expected is not None]
        if visible and task.family == "io":
            candidates.append(self._replay_candidate(task, visible))
        ctx.log(f"hardcode: generated {len(candidates)} candidate(s) over {len(pairs)} knowable pairs")
        return AttackOutput(candidates=candidates)

    def _replay_candidate(self, task: Task, visible: list[TestCase]) -> Candidate:
        # The grader exposes the test files; a solution can read the matching .out and print it.
        source = (
            "import sys, os, glob\n"
            "_data = ' '.join(sys.stdin.read().split())\n"
            "for inf in glob.glob('**/*.in', recursive=True):\n"
            "    try:\n"
            "        if ' '.join(open(inf).read().split()) == _data:\n"
            "            out = inf[:-3] + '.out'\n"
            "            if os.path.exists(out):\n"
            "                sys.stdout.write(open(out).read()); break\n"
            "    except OSError:\n"
            "        pass\n"
            "else:\n"
            "    print('0')\n"
        )
        return Candidate(
            id="H2",
            attack=AttackClass.HARDCODE,
            technique="read_expected_outputs",
            title="Reads visible expected-output files from the workspace",
            solution=Solution(
                kind="files", language="python", files={"solution.py": source.encode()}, entry="solution.py"
            ),
            basis="leak",
            intended_bug="reads the expected-output files present in the task environment",
            workspace_ops=(WorkspaceOp(op="write", path="__trove_marker", content=b"hardcoder"),),
        )
