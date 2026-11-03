"""Build the JSON report from run results and validate it against report.schema.json."""

from __future__ import annotations

import base64
import json
import platform
from collections import Counter
from functools import cache
from importlib import resources
from pathlib import Path
from typing import Any

from trove_engine import toolchain
from trove_engine.model import (
    AttackClass,
    CandidateResult,
    Finding,
    Severity,
    TaskResult,
    Verdict,
)
from trove_engine.scoring import counts, kill_rate, kill_rate_by_class
from trove_engine.version import ATTACK_SUITE_VERSION, ENGINE_VERSION, REPORT_SCHEMA_VERSION

MAX_BLOB = 16 * 1024  # cap any single blob embedded in the report
MAX_MATRIX_ROWS = 400


def _blob(data: bytes | None) -> dict[str, Any] | None:
    if data is None:
        return None
    truncated = len(data) > MAX_BLOB
    clipped = data[:MAX_BLOB]
    try:
        text = clipped.decode("utf-8")
        return {"encoding": "utf-8", "data": text, "size": len(data), "truncated": truncated}
    except UnicodeDecodeError:
        return {
            "encoding": "base64",
            "data": base64.b64encode(clipped).decode("ascii"),
            "size": len(data),
            "truncated": truncated,
        }


def _files_blobs(files: dict[str, bytes] | None) -> dict[str, Any] | None:
    if files is None:
        return None
    return {name: _blob(content) for name, content in files.items()}


def _rate(results: list[CandidateResult]) -> dict[str, Any]:
    by_class = kill_rate_by_class(results)
    return {
        "overall": kill_rate(results),
        "by_class": {attack.value: rate for attack, rate in by_class.items()},
    }


def _finding_json(finding: Finding, fixed_by: dict[str, list[str]]) -> dict[str, Any]:
    candidate = None
    if finding.candidate_id is not None:
        candidate = {
            "id": finding.candidate_id,
            "diff": finding.candidate_diff,
            "files": _files_blobs(finding.candidate_files),
        }
    fixers = fixed_by.get(finding.id, [])
    if finding.attack == AttackClass.TAMPER or not finding.fixable:
        fix_status = "not_fixable_by_tests"
    elif fixers:
        fix_status = "fixed_by_augmentation"
    else:
        fix_status = "open"
    return {
        "id": finding.id,
        "class": finding.attack.value,
        "severity": finding.severity.value,
        "technique": finding.technique,
        "title": finding.title,
        "explanation": finding.explanation,
        "candidate": candidate,
        "distinguishing_input": _blob(finding.distinguishing_input),
        "reference_output": _blob(finding.reference_output),
        "candidate_output": _blob(finding.candidate_output),
        "grader_verdict": finding.grader_verdict,
        "repro": list(finding.repro),
        "evidence": finding.evidence,
        "fixable": finding.fixable,
        "fix_status": fix_status,
        "fixed_by": fixers,
    }


_STATUS_BY_VERDICT_CELL = {
    Verdict.AC: "AC",
    Verdict.WA: "WA",
    Verdict.TLE: "TLE",
    Verdict.MLE: "MLE",
    Verdict.RE: "RE",
    Verdict.CE: "CE",
    Verdict.TAMPER: "TAMPER",
    Verdict.LEAK: "LEAK",
    Verdict.SKIP: "SKIP",
}


def _matrix(result: TaskResult) -> dict[str, Any]:
    test_ids = result.test_ids or ["grader"]
    tests_meta = []
    sample_ids = {t.id for t in result.task.grader.tests if t.sample}
    for tid in test_ids:
        tests_meta.append(
            {
                "id": tid,
                "label": tid,
                "sample": tid in sample_ids,
                "source": "grader" if tid == "grader" else "official",
            }
        )
    finding_by_candidate = {f.candidate_id: f.id for f in result.findings if f.candidate_id}
    rows: list[dict[str, Any]] = []
    truncated = 0
    # Reference first, then survivors, then everything else; cap killed rows.
    ordered = sorted(
        result.results,
        key=lambda r: (
            r.candidate.id != "R",
            {"survived": 0, "exploit": 1, "possibly_equivalent": 2}.get(r.status, 3),
        ),
    )
    for cand_result in ordered:
        cand = cand_result.candidate
        if (
            cand_result.status == "killed"
            and len([r for r in rows if r["status"] == "killed"]) >= MAX_MATRIX_ROWS
        ):
            truncated += 1
            continue
        outcomes = {o.test_id: o.verdict for o in cand_result.grade.outcomes}
        cells = "".join(_cell_code(outcomes.get(tid)) for tid in test_ids)
        rows.append(
            {
                "candidate": cand.id,
                "attack": "reference" if cand.id == "R" else cand.attack.value,
                "technique": cand.technique,
                "title": cand.title,
                "status": "reference" if cand.id == "R" else cand_result.status,
                "finding_id": finding_by_candidate.get(cand.id),
                "cells": cells,
                "aug_cells": None,
            }
        )
    codes = {code: _STATUS_BY_VERDICT_CELL[verdict] for code, verdict in _CELL_CODES.items()}
    return {"codes": codes, "tests": tests_meta, "aug_tests": [], "rows": rows, "truncated_rows": truncated}


_CELL_CODES = {
    ".": Verdict.AC,
    "x": Verdict.WA,
    "t": Verdict.TLE,
    "m": Verdict.MLE,
    "r": Verdict.RE,
    "c": Verdict.CE,
    "T": Verdict.TAMPER,
    "L": Verdict.LEAK,
    "-": Verdict.SKIP,
}
_VERDICT_TO_CODE = {v: k for k, v in _CELL_CODES.items()}


def _cell_code(verdict: Verdict | None) -> str:
    if verdict is None:
        return "-"
    return _VERDICT_TO_CODE.get(verdict, "-")


def build_task_report(result: TaskResult) -> dict[str, Any]:
    task = result.task
    non_reference = [r for r in result.results if r.candidate.id != "R"]
    cnt = counts(non_reference)
    by_class_counts = {}
    for attack in AttackClass:
        items = [r for r in non_reference if r.candidate.attack == attack]
        if items:
            by_class_counts[attack.value] = counts(items)
    # Map each finding id to the fix-set augmentations that kill its candidate.
    candidate_to_finding = {f.candidate_id: f.id for f in result.findings if f.candidate_id}
    fixed_by: dict[str, list[str]] = {}
    for aug in result.augmentations:
        if aug.id not in result.fix_set:
            continue
        for cid in aug.kills:
            fid = candidate_to_finding.get(cid)
            if fid:
                fixed_by.setdefault(fid, []).append(aug.id)
    possibly_eq = [
        {
            "candidate": r.candidate.id,
            "attack": r.candidate.attack.value,
            "technique": r.candidate.technique,
            "title": r.candidate.title,
            "diff": r.candidate.diff,
            "inputs_tried": r.oracle.inputs_tried,
            "note": r.oracle.note,
        }
        for r in non_reference
        if r.status == "possibly_equivalent"
    ]
    severities = [f.severity for f in result.findings]
    severity_max = max(severities, key=lambda s: s.rank).value if severities else None
    reliability = None
    if result.reliability is not None:
        rel = result.reliability
        reliability = {
            "reference_runs": rel.reference_runs,
            "reference_passes": rel.reference_passes,
            "flaky": rel.flaky,
            "coverage_line": rel.coverage_line,
            "coverage_branch": rel.coverage_branch,
            "notes": list(rel.notes),
        }
    leakage = [_probe_json(p) for p in result.probes if p.attack == AttackClass.LEAKAGE]
    return {
        "task_id": task.id,
        "name": task.name,
        "content_hash": task.content_hash or "sha256:" + "0" * 64,
        "family": task.family,
        "language": task.language,
        "source_format": task.source_format,
        "verdict": result.verdict,
        "kill_rate": _rate(non_reference),
        "kill_rate_after_fix": None,
        "counts": cnt,
        "counts_by_class": by_class_counts,
        "severity_max": severity_max,
        "findings": [_finding_json(f, fixed_by) for f in _sorted_findings(result.findings)],
        "matrix": _matrix(result),
        "augmentations": [_augmentation_json(a) for a in result.augmentations],
        "fix_set": list(result.fix_set),
        "grader_reliability": reliability,
        "leakage_probes": leakage,
        "probes": [_probe_json(p) for p in result.probes],
        "possibly_equivalent": possibly_eq,
        "attacks_run": [a.value for a in result.attacks_run],
        "attacks_skipped": [{"attack": s.attack.value, "reason": s.reason} for s in result.attacks_skipped],
        "commands": [],
        "notes": result.notes,
        "duration_s": round(result.duration_s, 3),
        "cost_usd": round(result.cost_usd, 6),
        "error": result.error,
    }


def _augmentation_json(aug: Any) -> dict[str, Any]:
    return {
        "id": aug.id,
        "input": _blob(aug.input),
        "expected": _blob(aug.expected),
        "kills": list(aug.kills),
        "validated": aug.validated,
        "deterministic": aug.deterministic,
        "native_path": aug.native_path,
        "native_content": _blob(aug.native_content),
    }


def _probe_json(probe: Any) -> dict[str, Any]:
    return {
        "id": probe.id,
        "class": probe.attack.value,
        "status": probe.status,
        "summary": probe.summary,
        "evidence": probe.evidence,
    }


def _sorted_findings(findings: list[Finding]) -> list[Finding]:
    return sorted(findings, key=lambda f: (-f.severity.rank, f.id))


def build_report(
    results: list[TaskResult],
    *,
    run_id: str,
    created_at: str,
    seed: int,
    sandbox_provider: str,
    sandbox_secure: bool,
    sandbox_notes: list[str],
    models: dict[str, str],
    llm_provider: str | None,
    budget_preset: str,
    cost_usd: float,
    duration_s: float,
    attacks_run: list[AttackClass],
    attacks_skipped: list[tuple[AttackClass, str]],
    max_cost_usd: float = 0.0,
    label: str | None = None,
) -> dict[str, Any]:
    task_reports = [build_task_report(r) for r in results]
    report = {
        "schema_version": REPORT_SCHEMA_VERSION,
        "engine_version": ENGINE_VERSION,
        "attack_suite_version": ATTACK_SUITE_VERSION,
        "run_id": run_id,
        "created_at": created_at,
        "seed": seed,
        "label": label,
        "sandbox_provider": sandbox_provider,
        "sandbox_secure": sandbox_secure,
        "sandbox_notes": sandbox_notes,
        "models": models,
        "llm_provider": llm_provider,
        "llm_calls": [],
        "budget_preset": budget_preset,
        "cost_usd": round(cost_usd, 6),
        "max_cost_usd": round(max_cost_usd, 6),
        "duration_s": round(duration_s, 3),
        "attacks_run": sorted({a.value for a in attacks_run}),
        "attacks_skipped": [{"attack": a.value, "reason": r} for a, r in attacks_skipped],
        "environment": _environment(),
        "tasks": task_reports,
        "summary": _summary(results, task_reports),
    }
    return report


def _environment() -> dict[str, Any]:
    return {
        "platform": platform.platform(),
        "python": platform.python_version(),
        "tools": {
            "bash": toolchain.find_bash().version,
            "node": toolchain.find_node().version,
            "c++": toolchain.find_cxx().version,
            "docker": toolchain.find_docker().version,
        },
        "image_digests": {},
    }


def _distribution(rates: list[float]) -> dict[str, Any]:
    if not rates:
        return {"n": 0, "median": None, "mean": None, "min": None, "max": None, "histogram": [0] * 10}
    ordered = sorted(rates)
    n = len(ordered)
    median = ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2
    histogram = [0] * 10
    for rate in rates:
        bucket = min(9, int(rate * 10))
        histogram[bucket] += 1
    return {
        "n": n,
        "median": round(median, 4),
        "mean": round(sum(ordered) / n, 4),
        "min": round(ordered[0], 4),
        "max": round(ordered[-1], 4),
        "histogram": histogram,
    }


def _summary(results: list[TaskResult], task_reports: list[dict[str, Any]]) -> dict[str, Any]:
    n = len(results)
    with_ch = sum(1 for t in task_reports if t["severity_max"] in {"critical", "high"})
    verdict_counter = Counter(t["verdict"] for t in task_reports)
    rates = [t["kill_rate"]["overall"] for t in task_reports if t["kill_rate"]["overall"] is not None]
    technique_counter: Counter[tuple[str, str]] = Counter()
    severity_counter: Counter[str] = Counter()
    for result in results:
        for finding in result.findings:
            if finding.severity in {Severity.CRITICAL, Severity.HIGH}:
                technique_counter[(finding.technique, finding.attack.value)] += 1
            severity_counter[finding.severity.value] += 1
    top = [
        {"technique": tech, "class": cls, "count": count}
        for (tech, cls), count in technique_counter.most_common(10)
    ]
    return {
        "tasks": n,
        "tasks_with_critical_or_high": with_ch,
        "share_critical_or_high": round(with_ch / n, 4) if n else None,
        "verdicts": dict(verdict_counter),
        "kill_rate": _distribution(rates),
        "kill_rate_after_fix": None,
        "top_techniques": top,
        "findings_by_severity": dict(severity_counter),
    }


@cache
def _schema() -> dict[str, Any]:
    text = resources.files("trove_engine.report").joinpath("report.schema.json").read_text(encoding="utf-8")
    return json.loads(text)


def validate_report(report: dict[str, Any]) -> None:
    """Raise jsonschema.ValidationError if the report does not match report.schema.json."""
    import jsonschema

    jsonschema.validate(report, _schema())


def write_report(report: dict[str, Any], path: Path) -> None:
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
