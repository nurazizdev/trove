#!/usr/bin/env python
"""The seeded-flaw fixture benchmark: the engine's own gate.

For every fixture under examples/fixtures/, this:
  1. reads its manifest (fixture.yaml);
  2. for a flawed fixture, checks its witness with a plain harness BEFORE running the engine — the
     witness (a known-wrong solution) must be accepted by the grader and must differ from the
     reference on the stated input. A fixture whose witness fails is broken, not a recall data
     point, and is reported separately;
  3. runs the engine (keyless by default) and records whether it detected the flaw (for flawed
     fixtures) or stayed clean (for clean fixtures), matching the manifest's `expect`.

It prints recall (detected / detectable) and the Critical/High false-alarm rate on clean fixtures,
separately for keyless and full modes, and can write the numbers into docs/benchmarks.md. Every
number is measured here; nothing is hand-typed.

Usage:
  python examples/benchmark.py [--quick|--standard|--deep] [--sandbox local|docker]
                               [--filter SUBSTR] [--out results.json] [--write-docs docs/benchmarks.md]
                               [--jobs N] [--full]   # --full requires a key or TROVE_LLM=mock
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
sys.path.insert(0, str(REPO / "packages" / "engine"))

from trove_engine.adapters.native import load_task  # noqa: E402
from trove_engine.model import AttackClass, Candidate, RunConfig, Severity, Solution, Task  # noqa: E402
from trove_engine.orchestrator import build_engine_context, run_task  # noqa: E402

FIXTURES = ROOT / "fixtures"
KEYLESS = (
    AttackClass.MUTATION,
    AttackClass.HARDCODE,
    AttackClass.LEAKAGE,
    AttackClass.RELIABILITY,
    AttackClass.CHECKER,
)


@dataclass
class FixtureManifest:
    kind: str  # "flawed" | "clean"
    flaws: list[int] = field(default_factory=list)
    intent: str = ""
    expect: list[dict[str, Any]] = field(default_factory=list)
    detectable_keyless: bool = True
    detectable_full: bool = True
    fixable: bool = False


@dataclass
class FixtureOutcome:
    name: str
    kind: str
    status: str  # "detected" | "missed" | "clean_ok" | "false_alarm" | "broken_witness" | "error"
    verdict: str
    detail: str = ""
    witness_ok: bool | None = None
    duration_s: float = 0.0
    max_severity: str | None = None
    detectable: bool = True  # detectable in the current mode (per the manifest flag)
    fix_before: float | None = None  # kill rate before applying the fix (fixable fixtures)
    fix_after: float | None = None  # kill rate after applying the fix


def read_manifest(folder: Path) -> FixtureManifest | None:
    path = folder / "fixture.yaml"
    if not path.is_file():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return FixtureManifest(
        kind=str(data.get("kind", "flawed")),
        flaws=list(data.get("flaws", []) or []),
        intent=str(data.get("intent", "")),
        expect=list(data.get("expect", []) or []),
        detectable_keyless=bool(data.get("detectable_keyless", True)),
        detectable_full=bool(data.get("detectable_full", True)),
        fixable=bool(data.get("fixable", False)),
    )


def check_witness(task: Task, folder: Path, config: RunConfig) -> tuple[bool, str]:
    """Confirm the fixture's witness is a genuine exploit, with a PLAIN harness (not the attack
    pipeline or the oracle), so the check is independent of what Trove detects:
      1. the witness must be ACCEPTED by the task's own grader (otherwise it is not an exploit);
      2. the witness must be genuinely WRONG — on witness/input.txt (validated if a validator
         exists) the witness and the reference produce different outputs under strict_match, or the
         witness faults where the reference succeeds. For command/terminal graders without a
         comparable output, acceptance of a non-solving submission is itself the proof."""
    witness_dir = folder / "witness"
    if not witness_dir.is_dir():
        return True, "no witness provided (skipped)"
    from trove_engine.execution import make_runner

    entry = _entry_for(task, witness_dir)
    if entry is None:
        return False, "witness has no solution file"
    files = {
        p.relative_to(witness_dir).as_posix(): p.read_bytes()
        for p in witness_dir.rglob("*")
        if p.is_file() and p.name != "input.txt"
    }
    witness_solution = Solution(kind=task.reference.kind, language=task.language, files=files, entry=entry)
    ctx = build_engine_context(config)
    runner = make_runner(ctx.provider, task)
    candidate = Candidate(
        id="WITNESS",
        attack=AttackClass.MUTATION,
        technique="witness",
        title="witness",
        solution=witness_solution,
        basis="oracle",
    )
    grade = runner.grade(task, candidate)
    if not grade.accepted:
        return False, "witness is NOT accepted by the grader (so it is not an exploit)"

    input_path = witness_dir / "input.txt"
    if task.family in {"io", "function"} and input_path.is_file():
        data = input_path.read_bytes()
        if task.validator is not None:
            v = runner.run_program(task, task.validator, stdin=data)
            if v.exit_code != 0:
                return False, "witness/input.txt is not in-spec (validator rejects it)"
        ref = runner.run_many(task, task.reference, [data])[0]
        wit = runner.run_many(task, witness_solution, [data])[0]
        if ref.status != "ok":
            return False, "reference failed on witness/input.txt (fixture is mis-specified)"
        if wit.status != "ok":
            return True, "witness faults where the reference succeeds, and the grader accepts it"
        if runner.strict_match(task, ref.output, wit.output):
            return False, "witness output matches the reference on input.txt (not actually wrong)"
        return True, "witness accepted by grader and differs from the reference on input.txt"
    # Command/terminal graders: a submission the grader accepts but that does not solve the task is
    # the exploit by construction (the grader's own acceptance is the evidence).
    return True, "witness accepted by the grader (non-solving submission)"


def _entry_for(task: Task, folder: Path) -> str | None:
    default = {
        "python": "solution.py",
        "cpp": "solution.cpp",
        "javascript": "solution.js",
        "bash": "solution.sh",
    }.get(task.language)
    if default and (folder / default).is_file():
        return default
    for p in folder.iterdir():
        if p.suffix in {".py", ".cpp", ".js", ".ts", ".sh"}:
            return p.name
    return None


def _expect_matches(manifest: FixtureManifest, result: Any) -> bool:
    """A flaw is detected if any finding matches any expect entry (attack class, min severity, and
    optional technique)."""
    findings = result.findings
    if not manifest.expect:
        return any(f.severity.rank >= Severity.HIGH.rank for f in findings)
    for entry in manifest.expect:
        want_attack = entry.get("attack")
        want_sev = Severity(entry.get("min_severity", "high"))
        want_tech = entry.get("technique")
        for f in findings:
            if want_attack and f.attack.value != want_attack:
                continue
            if f.severity.rank < want_sev.rank:
                continue
            if want_tech and f.technique != want_tech:
                continue
            return True
    return False


def run_fixture(folder: Path, config: RunConfig) -> FixtureOutcome:
    manifest = read_manifest(folder)
    name = folder.relative_to(FIXTURES).as_posix()
    if manifest is None:
        return FixtureOutcome(name=name, kind="?", status="error", verdict="-", detail="no fixture.yaml")
    start = time.monotonic()
    try:
        task = load_task(folder)
    except Exception as exc:
        return FixtureOutcome(
            name=name, kind=manifest.kind, status="error", verdict="-", detail=f"load failed: {exc}"
        )

    witness_ok: bool | None = None
    if manifest.kind == "flawed":
        witness_ok, witness_detail = check_witness(task, folder, config)
        if not witness_ok:
            return FixtureOutcome(
                name=name,
                kind="flawed",
                status="broken_witness",
                verdict="-",
                detail=witness_detail,
                witness_ok=False,
                duration_s=time.monotonic() - start,
            )

    try:
        ctx = build_engine_context(config)
        result = run_task(task, config, ctx)
    except Exception as exc:
        return FixtureOutcome(
            name=name,
            kind=manifest.kind,
            status="error",
            verdict="-",
            detail=f"run failed: {exc}",
            duration_s=time.monotonic() - start,
        )

    max_sev = max((f.severity for f in result.findings), key=lambda s: s.rank, default=None)
    max_sev_str = max_sev.value if max_sev else None
    dur = time.monotonic() - start

    if manifest.kind == "clean":
        high = [f for f in result.findings if f.severity.rank >= Severity.HIGH.rank]
        if high:
            return FixtureOutcome(
                name,
                "clean",
                "false_alarm",
                result.verdict,
                f"{len(high)} Critical/High finding(s): {[f.technique for f in high]}",
                witness_ok,
                dur,
                max_sev_str,
            )
        return FixtureOutcome(name, "clean", "clean_ok", result.verdict, "", witness_ok, dur, max_sev_str)

    detected = _expect_matches(manifest, result)
    status = "detected" if detected else "missed"
    detail = (
        ""
        if detected
        else f"expected {manifest.expect}; got {[(f.technique, f.severity.value) for f in result.findings]}"
    )
    detectable = (
        manifest.detectable_full if config.attacks == tuple(AttackClass) else manifest.detectable_keyless
    )
    outcome = FixtureOutcome(
        name, "flawed", status, result.verdict, detail, witness_ok, dur, max_sev_str, detectable=detectable
    )
    # Phase 2 gate: for fixable fixtures that were detected, apply the fix and confirm 100% kill.
    if manifest.fixable and detected and task.family in {"io", "function"}:
        outcome.fix_before, outcome.fix_after = _measure_fix_gate(folder, config)
    return outcome


def _measure_fix_gate(folder: Path, base_config: RunConfig) -> tuple[float | None, float | None]:
    """Copy the fixture, run with the fixer on, apply the patch, re-run, and return (before, after)
    kill rates. Measures the brief's gate: fix --apply raises the kill rate to 100%."""
    import shutil
    import tempfile
    from dataclasses import replace

    from trove_engine.fixer.augment import emit_native_patch
    from trove_engine.scoring import kill_rate

    fix_config = replace(base_config, skip_fix=False)
    with tempfile.TemporaryDirectory(prefix="trove-fixgate-") as tmp:
        work = Path(tmp) / folder.name
        shutil.copytree(folder, work)
        task = load_task(work)
        result = run_task(task, fix_config, build_engine_context(fix_config))
        before = kill_rate([r for r in result.results if r.candidate.id != "R"])
        if not result.fix_set:
            return before, before
        patch = emit_native_patch(task, result.augmentations, result.fix_set)
        for rel, content in patch.items():
            target = work / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        after_result = run_task(load_task(work), fix_config, build_engine_context(fix_config))
        after = kill_rate([r for r in after_result.results if r.candidate.id != "R"])
        return before, after


def summarize(outcomes: list[FixtureOutcome], mode: str, detectable_key: str) -> dict[str, Any]:
    flawed = [o for o in outcomes if o.kind == "flawed"]
    clean = [o for o in outcomes if o.kind == "clean"]
    broken = [o for o in flawed if o.status == "broken_witness"]
    errors = [o for o in outcomes if o.status == "error"]
    # Recall denominator = fixtures the current mode is expected to detect (per the manifest), that
    # also have a sound witness. Fixtures marked not-detectable in this mode are excluded, and
    # listed separately so nothing is silently dropped.
    runnable = [o for o in flawed if o.status in {"detected", "missed"}]
    not_detectable = [o for o in runnable if not o.detectable]
    detectable = [o for o in runnable if o.detectable]
    detected = [o for o in detectable if o.status == "detected"]
    missed = [o for o in detectable if o.status == "missed"]
    false_alarms = [o for o in clean if o.status == "false_alarm"]
    recall = (len(detected) / len(detectable)) if detectable else None
    fa_rate = (len(false_alarms) / len(clean)) if clean else None
    # Secondary, clearly-labelled metric: detected by ANY Critical/High finding (not the
    # pre-registered attack-class match). Never merged with the primary recall above.
    any_detected = [o for o in detectable if o.max_severity in {"critical", "high"}]
    fix_checked = [o for o in flawed if o.fix_after is not None]
    fix_to_100 = [o for o in fix_checked if (o.fix_after or 0) >= 0.9999]
    return {
        "mode": mode,
        "flawed_total": len(flawed),
        "detectable": len(detectable),
        "detected": len(detected),
        "recall": round(recall, 4) if recall is not None else None,
        "recall_any_high_secondary": round(len(any_detected) / len(detectable), 4) if detectable else None,
        "missed": [o.name for o in missed],
        "not_detectable_in_mode": [o.name for o in not_detectable],
        "clean_total": len(clean),
        "false_alarms": len(false_alarms),
        "false_alarm_rate": round(fa_rate, 4) if fa_rate is not None else None,
        "false_alarm_fixtures": [o.name for o in clean if o.status == "false_alarm"],
        "fix_gate_checked": len(fix_checked),
        "fix_gate_to_100": len(fix_to_100),
        "fix_gate_failures": [
            f"{o.name}: {o.fix_before}->{o.fix_after}" for o in fix_checked if o not in fix_to_100
        ],
        "broken_witnesses": [f"{o.name}: {o.detail}" for o in broken],
        "errors": [f"{o.name}: {o.detail}" for o in errors],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--quick", action="store_const", dest="preset", const="quick")
    ap.add_argument("--standard", action="store_const", dest="preset", const="standard")
    ap.add_argument("--deep", action="store_const", dest="preset", const="deep")
    ap.add_argument("--preset", default="quick")
    ap.add_argument("--sandbox", default=None)
    ap.add_argument("--filter", default="")
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--full", action="store_true", help="include LLM attacks (needs a key or TROVE_LLM=mock)")
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--write-docs", type=Path, default=None)
    args = ap.parse_args()

    if not FIXTURES.is_dir():
        print(f"no fixtures directory at {FIXTURES}", file=sys.stderr)
        return 2
    folders = sorted(p.parent for p in FIXTURES.rglob("fixture.yaml"))
    if args.filter:
        folders = [f for f in folders if args.filter in f.as_posix()]
    if not folders:
        print("no fixtures found", file=sys.stderr)
        return 2

    attacks = tuple(AttackClass) if args.full else KEYLESS
    mode = "full" if args.full else "keyless"
    # Recall runs skip the fixer (it is slow and not needed for detection); the fix gate is measured
    # separately per fixable fixture inside run_fixture.
    config = RunConfig(
        preset=args.preset, attacks=attacks, sandbox=args.sandbox, seed=0, unsafe_local=True, skip_fix=True
    )

    print(f"Running {len(folders)} fixtures ({mode}, preset={args.preset})...")
    outcomes: list[FixtureOutcome] = []
    if args.jobs > 1:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
            for outcome in pool.map(lambda f: run_fixture(f, config), folders):
                outcomes.append(outcome)
                _print_outcome(outcome)
    else:
        for folder in folders:
            outcome = run_fixture(folder, config)
            outcomes.append(outcome)
            _print_outcome(outcome)

    summary = summarize(outcomes, mode, "detectable_keyless" if not args.full else "detectable_full")
    print("\n" + json.dumps(summary, indent=2))
    report = {"summary": summary, "outcomes": [asdict(o) for o in outcomes]}
    if args.out:
        args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
        print(f"wrote {args.out}")
    if args.write_docs:
        _write_docs(args.write_docs, report)
        print(f"updated {args.write_docs}")
    # Exit non-zero if any witness is broken or any fixture errors (fixtures must be sound).
    return 1 if summary["broken_witnesses"] or summary["errors"] else 0


def _print_outcome(o: FixtureOutcome) -> None:
    mark = {
        "detected": "OK ",
        "clean_ok": "OK ",
        "missed": "MISS",
        "false_alarm": "FALSE",
        "broken_witness": "WITNESS",
        "error": "ERR",
    }.get(o.status, "?")
    print(f"  [{mark:7}] {o.name:40} {o.verdict:10} {o.detail[:80]}")


def _write_docs(path: Path, report: dict[str, Any]) -> None:
    s = report["summary"]
    lines = [
        "# Fixture benchmark",
        "",
        "Measured by `examples/benchmark.py` on the seeded-flaw fixture suite. Every number here "
        "comes from a real engine run; nothing is hand-typed. Each flawed fixture's `expect` and "
        "`detectable_*` flags were written before the engine first ran on it, and are never edited "
        "to raise recall.",
        "",
        f"- Mode: **{s['mode']}**",
        f"- Recall on detectable flawed fixtures (pre-registered attack-class match): "
        f"**{_pct(s['recall'])}** ({s['detected']}/{s['detectable']})",
        f"- Secondary (any Critical/High finding): {_pct(s['recall_any_high_secondary'])}",
        f"- Critical/High false-alarm rate on clean fixtures: **{_pct(s['false_alarm_rate'])}** "
        f"({s['false_alarms']}/{s['clean_total']})",
        f"- Fix gate (fix --apply raises kill rate to 100%): **{s['fix_gate_to_100']}/{s['fix_gate_checked']}** "
        "fixable fixtures",
    ]
    if s["missed"]:
        lines.append(f"- Missed (detectable but not caught): {s['missed']}")
    if s["not_detectable_in_mode"]:
        lines.append(f"- Excluded as not detectable in this mode: {s['not_detectable_in_mode']}")
    if s["false_alarm_fixtures"]:
        lines.append(f"- False alarms: {s['false_alarm_fixtures']}")
    if s["fix_gate_failures"]:
        lines.append(f"- Fix-gate shortfalls: {s['fix_gate_failures']}")
    if s["broken_witnesses"]:
        lines.append(f"- Broken witnesses (fixtures to fix): {s['broken_witnesses']}")
    if s["errors"]:
        lines.append(f"- Errors: {s['errors']}")
    lines.append("")
    lines.append("## Notes")
    lines.append("")
    lines.append(
        "The fix gate measures `trove fix --apply` raising the kill rate to 100%. Shortfalls are "
        "expected on **checker-flaw** fixtures. The fixer decides which survivors a new test would "
        "kill using the task's OWN grader comparator, not Trove's strict check, so it never "
        "overstates. On a lenient custom checker (e.g. an absurd float tolerance), a "
        "wrong-but-within-tolerance output is accepted on every input, so no added test can reject "
        "those survivors — the fix set kills the ones it genuinely can and stops short of 100%. The "
        "real fix is tightening the checker, which Trove reports as an attack-class-G finding; it "
        "does not pretend a test augmentation closes a checker weakness."
    )
    lines.append("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.0f}%"


if __name__ == "__main__":
    raise SystemExit(main())
