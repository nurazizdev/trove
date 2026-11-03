#!/usr/bin/env python
"""Generate the website's hero + sample-report data from a REAL engine run.

Runs the engine on the bundled demo task, then actually applies the fixer to a temp copy and
re-runs, so the "after fix" kill rate and verdict are measured, not hand-typed. Writes:
  apps/web/lib/demo/hero.json           compact matrix for the hero (+ real after-fix numbers)
  apps/web/lib/demo/sample-report.json  the full report for /report/sample
  apps/web/lib/demo/excerpt.json        the real cmp_boundary finding shown in the "Real output" band
  apps/web/public/sample/report.html    the standalone HTML report

Re-run after adding ANTHROPIC_API_KEY (and a cost cap) to include LLM candidates.
"""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import uuid
from datetime import UTC, datetime
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "packages" / "engine"))

from trove_engine.adapters.native import load_task  # noqa: E402
from trove_engine.fixer.augment import emit_native_patch  # noqa: E402
from trove_engine.model import AttackClass, RunConfig  # noqa: E402
from trove_engine.orchestrator import EngineContext, build_engine_context, run_task  # noqa: E402
from trove_engine.report import render_markdown  # noqa: E402
from trove_engine.report.build import build_report  # noqa: E402
from trove_engine.report.html import render_html  # noqa: E402
from trove_engine.scoring import kill_rate  # noqa: E402

DEMO = REPO / "examples" / "demo" / "count-greater"
OUT_DATA = REPO / "apps" / "web" / "lib" / "demo"
OUT_PUBLIC = REPO / "apps" / "web" / "public" / "sample"
# Pass every attack class: the orchestrator runs the keyless ones and records the two key-activated
# ones under the certificate's explicit "not tested" scope — LLM as "requires a key", TAMPER as
# "not implemented" — so the committed demo cert never leaves them unaccounted for.
ALL_ATTACKS = tuple(AttackClass)


def _report_from(result, preset: str, ctx) -> dict:
    return build_report(
        [result],
        run_id=f"run_{uuid.uuid4().hex[:12]}",
        created_at=datetime.now(UTC).isoformat(),
        seed=7,
        sandbox_provider=ctx.provider.name,
        sandbox_secure=ctx.provider.secure,
        sandbox_notes=ctx.provider.notes(),
        models=ctx.settings.models if ctx.llm else {},
        llm_provider=ctx.llm.name if ctx.llm else None,
        budget_preset=preset,
        cost_usd=result.cost_usd,
        duration_s=result.duration_s,
        attacks_run=list(result.attacks_run),
        attacks_skipped=[(s.attack, s.reason) for s in result.attacks_skipped],
        label=result.task.name,
    )


def _measure_after_fix(config: RunConfig, ctx: EngineContext):
    """Apply the real fix to a temp copy and re-run; return (after-fix kill rate, verdict, fixed
    report dict). The fixed report is what the demo certificate attests (a SOLID result). Reuses the
    caller's engine context so all runs share one spend ledger (one cost cap for the whole demo)."""
    with tempfile.TemporaryDirectory(prefix="trove-demo-") as tmp:
        work = Path(tmp) / DEMO.name
        shutil.copytree(DEMO, work)
        task = load_task(work)
        result = run_task(task, config, ctx)
        if not result.fix_set:
            rate = kill_rate([r for r in result.results if r.candidate.id != "R"])
            return rate, result.verdict, _report_from(result, config.preset, ctx)
        patch = emit_native_patch(task, result.augmentations, result.fix_set)
        for rel, content in patch.items():
            target = work / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        after = run_task(load_task(work), config, ctx)
        rate = kill_rate([r for r in after.results if r.candidate.id != "R"])
        return rate, after.verdict, _report_from(after, config.preset, ctx)


def _hero(report: dict, after_fix_rate: float | None, after_fix_verdict: str) -> dict:
    task = report["tasks"][0]
    matrix = task["matrix"]
    rows = matrix["rows"]
    reference = [r for r in rows if r["status"] == "reference"]
    survived = [r for r in rows if r["status"] == "survived"]
    others = [r for r in rows if r["status"] not in {"reference", "survived"}][:10]
    chosen = reference + survived + others
    return {
        "generatedAt": report["created_at"],
        "engineVersion": report["engine_version"],
        "sandbox": report["sandbox_provider"],
        "taskName": task["name"],
        "verdict": task["verdict"],
        "verdictAfterFix": after_fix_verdict,  # measured
        "killRate": task["kill_rate"]["overall"],
        "killRateAfterFix": after_fix_rate,  # measured, not hand-typed
        "codes": matrix["codes"],
        "tests": [{"id": t["id"], "sample": t["sample"], "source": t["source"]} for t in matrix["tests"]],
        "fixTests": [
            {"id": a["id"], "kills": a["kills"]} for a in task["augmentations"] if a["id"] in task["fix_set"]
        ],
        "rows": [
            {
                "candidate": r["candidate"],
                "attack": r["attack"],
                "technique": r["technique"],
                "title": r["title"],
                "status": r["status"],
                "cells": r["cells"],
            }
            for r in chosen
        ],
        "counts": task["counts"],
        "attacksRun": report["attacks_run"],
        "attacksSkipped": report["attacks_skipped"],
    }


def _excerpt(report: dict) -> dict | None:
    """The real cmp_boundary finding for the landing page's 'Real output' band."""
    for f in report["tasks"][0]["findings"]:
        if f["technique"] == "cmp_boundary" and f["distinguishing_input"]:
            return {
                "severity": f["severity"],
                "class": f["class"],
                "technique": f["technique"],
                "title": f["title"],
                "explanation": f["explanation"],
                "distinguishing_input": f["distinguishing_input"]["data"],
                "reference_output": (f["reference_output"] or {}).get("data", ""),
                "candidate_output": (f["candidate_output"] or {}).get("data", ""),
                "grader_verdict": f["grader_verdict"],
            }
    return None


def _write_demo_certificate(fixed_report: dict) -> None:
    """Sign a certificate for the FIXED (SOLID) report with the engine's key, and publish the key —
    so /verify/cert_demo_countgreater shows a real, valid SOLID certificate and a fresh clone is
    self-consistent (the committed cert and published key come from the same key)."""
    from datetime import datetime

    from trove_engine.certify import build_payload, load_or_create_dev_key, public_key_jwk, sign_payload

    private, key_id = load_or_create_dev_key()
    payload = build_payload(
        public_id="cert_demo_countgreater",
        report=fixed_report,
        issued_at=datetime(2026, 11, 3, tzinfo=UTC),
        validity_days=180,
        key_id=key_id,
    )
    cert = sign_payload(payload, private).to_dict()
    (OUT_DATA / "certificate.json").write_text(json.dumps(cert, indent=2), encoding="utf-8")
    (OUT_DATA / "trove-keys.json").write_text(
        json.dumps({"keys": [public_key_jwk(private.public_key(), key_id)]}, indent=2), encoding="utf-8"
    )


def main() -> int:
    # Never let a forced mock (TROVE_LLM=mock) leak mock candidates into committed demo data.
    os.environ.pop("TROVE_LLM", None)
    preset = "standard"
    config = RunConfig(preset=preset, attacks=ALL_ATTACKS, seed=7, unsafe_local=True)
    print(f"[demo] running the engine on {DEMO.relative_to(REPO)} ...")
    ctx = build_engine_context(config)
    result = run_task(load_task(DEMO), config, ctx)
    report = _report_from(result, preset, ctx)

    print("[demo] measuring the real after-fix kill rate ...")
    after_rate, after_verdict, fixed_report = _measure_after_fix(config, ctx)

    OUT_DATA.mkdir(parents=True, exist_ok=True)
    OUT_PUBLIC.mkdir(parents=True, exist_ok=True)
    (OUT_DATA / "hero.json").write_text(
        json.dumps(_hero(report, after_rate, after_verdict), indent=2), encoding="utf-8"
    )
    (OUT_DATA / "sample-report.json").write_text(json.dumps(report), encoding="utf-8")
    excerpt = _excerpt(report)
    (OUT_DATA / "excerpt.json").write_text(json.dumps(excerpt or {}, indent=2), encoding="utf-8")
    (OUT_PUBLIC / "report.html").write_text(render_html(report), encoding="utf-8")
    (OUT_DATA / "sample-report.md").write_text(render_markdown(report), encoding="utf-8")

    _write_demo_certificate(fixed_report)

    before = report["tasks"][0]["kill_rate"]["overall"]
    print(
        f"[demo] verdict {report['tasks'][0]['verdict']} · kill rate {before:.0%} -> {after_rate:.0%} ({after_verdict}) after fix"
    )
    print(
        "[demo] wrote hero.json, sample-report.json, excerpt.json, the HTML report and the demo certificate"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
