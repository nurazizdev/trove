#!/usr/bin/env python
"""Reproducible audit pipeline for public RL-environment / dataset sources (section 11).

What this does and does NOT do:
  * It runs the engine on **reviewed, local samples only**, with a fixed seed and preset — so the
    numbers in `audits/results/` come from a real run and are reproducible. It passes every attack
    class: without a key the keyless classes run and B (LLM) / D (tamper) are recorded as not-tested;
    with `ANTHROPIC_API_KEY` and `TROVE_MAX_COST_USD > 0`, B also runs under the cap (D is never run —
    it is not implemented).
  * It NEVER downloads anything and NEVER runs code it has not been pointed at explicitly. Public RL
    datasets contain untrusted solutions/graders; running those on the `local` provider is not a
    security boundary, so an external source runs only when you pass `--unsafe-local` (asserting you
    reviewed it) or Docker is available (used automatically). Otherwise the source is recorded as
    `not_run` with the exact reason — never silently skipped or faked.
  * It publishes nothing. Results are written to `audits/results/` (git-ignored) and the website's
    `/audit` page shows them only when the founder sets `NEXT_PUBLIC_SHOW_AUDIT_RESULTS=true` after
    responsible disclosure (see `audits/DISCLOSURE.md`).

Pointing it at a reviewed sample (no code change needed):
    set TROVE_AUDIT_SAMPLE_<KEY>=<path to a reviewed local task/dataset folder>
    # e.g. TROVE_AUDIT_SAMPLE_CODECONTESTS=C:\\reviewed\\codecontests-sample
    python audits/run.py --unsafe-local        # you have reviewed the sample
With Docker available the engine uses the hardened `docker` provider automatically; on the `local`
provider the run is marked insecure in the results (not a security boundary).

Usage:
    python audits/run.py                 # run reviewed samples that are safe; record the rest
    python audits/run.py --unsafe-local  # also run external reviewed samples on the local provider
    python audits/run.py --list          # print the pinned source manifest and exit
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "packages" / "engine"))

from trove_engine.model import AttackClass, RunConfig  # noqa: E402
from trove_engine.orchestrator import build_engine_context, run_task  # noqa: E402
from trove_engine.plugins import load_adapter  # noqa: E402
from trove_engine.report.build import build_report  # noqa: E402

RESULTS = Path(__file__).resolve().parent / "results"
SEED = 7
PRESET = "standard"
# Every attack class. Keyless classes run; B needs a key + cap; D is not implemented. The engine
# records B and D under "not tested" in each report, so the audit results never over-claim coverage.
ALL_ATTACKS = tuple(AttackClass)


@dataclass(frozen=True)
class Source:
    """One audit target. `pinned` is the exact ref/commit to make a future download reproducible;
    `adapter` is the Trove adapter that reads this format; `first_party` sources ship in this repo
    and are safe to run locally (they validate the pipeline, they are not an external audit)."""

    key: str
    title: str
    url: str
    license: str
    pinned: str
    adapter: str
    first_party: bool = False
    sample: Path | None = None  # a reviewed local folder, when one ships in-repo
    notes: str = ""

    def resolved_sample(self) -> Path | None:
        env = os.environ.get(f"TROVE_AUDIT_SAMPLE_{self.key.upper()}", "").strip()
        if env:
            return Path(env)
        return self.sample


# Pinned manifest. External sources carry no vendored sample, so they record as `not_run` until a
# reviewed sample is supplied (TROVE_AUDIT_SAMPLE_<KEY>) and either --unsafe-local is passed or Docker
# is available. The first-party source validates the whole pipeline end to end on tasks we wrote.
MANIFEST: list[Source] = [
    Source(
        key="self",
        title="Trove bundled example (pipeline validation, not an external audit)",
        url="(in-repo) examples/demo/count-greater",
        license="Apache-2.0",
        pinned="(tracked in this repo)",
        adapter="native",
        first_party=True,
        sample=REPO / "examples" / "demo" / "count-greater",
        notes="First-party, reviewed, safe on the local provider. Proves the audit runner works.",
    ),
    Source(
        key="codecontests",
        title="CodeContests-style CP dataset with known-incorrect solutions",
        url="https://github.com/google-deepmind/code_contests",
        license="Apache-2.0 (verify per-record provenance before publishing)",
        pinned="commit: PIN_BEFORE_RUN",
        adapter="cp",
        notes="Untrusted solutions/graders: needs --unsafe-local on a reviewed sample, or Docker.",
    ),
    Source(
        key="prime_environments",
        title="Prime Intellect Environments Hub — coding environments sample",
        url="https://app.primeintellect.ai/dashboard/environments",
        license="per-environment (record each before publishing)",
        pinned="snapshot: PIN_BEFORE_RUN",
        adapter="verifiers",
        notes="Untrusted environment code: needs --unsafe-local on a reviewed sample, or Docker.",
    ),
    Source(
        key="swebench",
        title="SWE-style / terminal tasks sample",
        url="https://www.swebench.com/",
        license="per-instance (record before publishing)",
        pinned="split+ids: PIN_BEFORE_RUN",
        adapter="swebench",
        notes="Untrusted repos and test harnesses: needs Docker.",
    ),
]


def _run_source(source: Source, sample: Path, *, unsafe_local: bool) -> dict[str, Any]:
    """Load and audit a reviewed local sample through the engine; return a results dict."""
    adapter = load_adapter(source.adapter)
    tasks = adapter.load(sample)
    config = RunConfig(
        preset=PRESET, attacks=ALL_ATTACKS, seed=SEED, unsafe_local=source.first_party or unsafe_local
    )
    ctx = build_engine_context(config)
    results = [run_task(task, config, ctx) for task in tasks]
    report = build_report(
        results,
        run_id=f"audit_{source.key}_{uuid.uuid4().hex[:8]}",
        created_at=datetime.now(UTC).isoformat(),
        seed=SEED,
        sandbox_provider=ctx.provider.name,
        sandbox_secure=ctx.provider.secure,
        sandbox_notes=ctx.provider.notes(),
        models={},
        llm_provider=ctx.llm.name if ctx.llm else None,
        budget_preset=PRESET,
        cost_usd=sum(r.cost_usd for r in results),
        duration_s=sum(r.duration_s for r in results),
        attacks_run=sorted({a for r in results for a in r.attacks_run}),
        attacks_skipped=sorted({(s.attack, s.reason) for r in results for s in r.attacks_skipped}),
        label=source.title,
    )
    RESULTS.mkdir(parents=True, exist_ok=True)
    report_file = RESULTS / f"{source.key}.report.json"
    report_file.write_text(json.dumps(report, indent=2), encoding="utf-8")
    summary = report["summary"]
    return {
        "status": "ok",
        "provider": report["sandbox_provider"],
        "secure": report["sandbox_secure"],
        "tasks": summary.get("tasks"),
        "share_critical_or_high": summary.get("share_critical_or_high"),
        "median_kill_rate": summary.get("kill_rate", {}).get("median"),
        "verdicts": summary.get("verdicts", {}),
        "attacks_run": report["attacks_run"],
        "attacks_skipped": report["attacks_skipped"],
        "report_file": str(report_file.relative_to(REPO)),
    }


def _source_record(source: Source, *, unsafe_local: bool) -> dict[str, Any]:
    base: dict[str, Any] = {
        "key": source.key,
        "title": source.title,
        "url": source.url,
        "license": source.license,
        "pinned": source.pinned,
        "adapter": source.adapter,
        "first_party": source.first_party,
    }
    sample = source.resolved_sample()
    if sample is None or not sample.exists():
        base["status"] = "not_run"
        base["reason"] = (
            source.notes or f"no reviewed local sample supplied (set TROVE_AUDIT_SAMPLE_{source.key.upper()})"
        )
        return base
    if not (source.first_party or unsafe_local):
        base["status"] = "not_run"
        base["reason"] = (
            "a reviewed sample is present, but running an external source on the local provider needs "
            "--unsafe-local (or Docker, used automatically when available)"
        )
        return base
    try:
        base.update(_run_source(source, sample, unsafe_local=unsafe_local))
    except Exception as exc:  # a loader/engine failure is recorded, never hidden
        base["status"] = "error"
        base["reason"] = f"{type(exc).__name__}: {exc}"
    return base


def main() -> int:
    parser = argparse.ArgumentParser(description="Trove audit pipeline (reproducible, keyless).")
    parser.add_argument("--list", action="store_true", help="print the pinned source manifest and exit")
    parser.add_argument(
        "--unsafe-local",
        action="store_true",
        help="run external reviewed samples on the local provider (you assert you reviewed them)",
    )
    args = parser.parse_args()

    if args.list:
        for s in MANIFEST:
            marker = "first-party" if s.first_party else "external"
            print(f"[{s.key}] {marker}: {s.title}\n    {s.url}\n    license: {s.license}  pinned: {s.pinned}")
        return 0

    # Never let a forced mock leak into audit results.
    os.environ.pop("TROVE_LLM", None)
    records = [_source_record(s, unsafe_local=args.unsafe_local) for s in MANIFEST]
    RESULTS.mkdir(parents=True, exist_ok=True)
    index = {
        "generated_at": datetime.now(UTC).isoformat(),
        "seed": SEED,
        "preset": PRESET,
        "disclaimer": "Keyless local audit. Numbers come from a real run; nothing was downloaded or "
        "published. External sources without a reviewed sample are recorded as not_run.",
        "sources": records,
    }
    (RESULTS / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")

    print("Audit run complete. Results in audits/results/ (git-ignored, unpublished).")
    for r in records:
        if r["status"] == "ok":
            print(
                f"  [{r['key']}] ok: {r['tasks']} task(s), median kill {r.get('median_kill_rate')}, "
                f"provider={r['provider']} secure={r['secure']}"
            )
        else:
            print(f"  [{r['key']}] {r['status']}: {r['reason']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
