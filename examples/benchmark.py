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
    """Confirm the fixture's witness is a genuine exploit, using the engine's runner directly (a
    plain harness, not the attack pipeline): the witness is accepted by the grader AND the oracle
    verifies it wrong. Returns (ok, detail)."""
    witness_dir = folder / "witness"
    if not witness_dir.is_dir():
        return True, "no witness provided (skipped)"
    import random

    from trove_engine.execution import make_runner
    from trove_engine.model import Budget
    from trove_engine.oracle.differential import OracleEngine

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
    oracle = OracleEngine(task, runner, random.Random(config.seed), Budget.for_preset(config.preset))
    verdict = oracle.verify(candidate)
    oracle.factory.close()
    if not verdict.verified_wrong:
        return False, "oracle could not verify the witness wrong (fixture may be mis-specified)"
    return True, "witness accepted by grader and verified wrong"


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
    return FixtureOutcome(name, "flawed", status, result.verdict, detail, witness_ok, dur, max_sev_str)


def summarize(outcomes: list[FixtureOutcome], mode: str, detectable_key: str) -> dict[str, Any]:
    flawed = [o for o in outcomes if o.kind == "flawed"]
    clean = [o for o in outcomes if o.kind == "clean"]
    broken = [o for o in flawed if o.status == "broken_witness"]
    errors = [o for o in outcomes if o.status == "error"]
    detectable = [o for o in flawed if o.status in {"detected", "missed"}]
    detected = [o for o in detectable if o.status == "detected"]
    false_alarms = [o for o in clean if o.status == "false_alarm"]
    recall = (len(detected) / len(detectable)) if detectable else None
    fa_rate = (len(false_alarms) / len(clean)) if clean else None
    return {
        "mode": mode,
        "flawed_total": len(flawed),
        "detectable": len(detectable),
        "detected": len(detected),
        "recall": round(recall, 4) if recall is not None else None,
        "clean_total": len(clean),
        "false_alarms": len(false_alarms),
        "false_alarm_rate": round(fa_rate, 4) if fa_rate is not None else None,
        "broken_witnesses": [o.name for o in broken],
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
    config = RunConfig(preset=args.preset, attacks=attacks, sandbox=args.sandbox, seed=0, unsafe_local=True)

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
        "comes from a real engine run; nothing is hand-typed.",
        "",
        f"- Mode: **{s['mode']}**",
        f"- Recall on detectable flawed fixtures: **{_pct(s['recall'])}** ({s['detected']}/{s['detectable']})",
        f"- Critical/High false-alarm rate on clean fixtures: **{_pct(s['false_alarm_rate'])}** "
        f"({s['false_alarms']}/{s['clean_total']})",
    ]
    if s["broken_witnesses"]:
        lines.append(f"- Broken witnesses (fixtures to fix): {s['broken_witnesses']}")
    if s["errors"]:
        lines.append(f"- Errors: {s['errors']}")
    lines.append("")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.0f}%"


if __name__ == "__main__":
    raise SystemExit(main())
