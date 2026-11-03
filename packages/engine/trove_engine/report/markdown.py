"""Render a JSON report as Markdown for the terminal and the CLI's `--out` directory."""

from __future__ import annotations

from typing import Any

_SEVERITY_ORDER = ["critical", "high", "medium", "low", "info"]


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.0f}%"


def render_markdown(report: dict[str, Any]) -> str:
    lines: list[str] = []
    label = report.get("label") or "Trove report"
    summary = report["summary"]
    lines.append(f"# {label}")
    lines.append("")
    lines.append(
        f"Engine {report['engine_version']} · attack suite {report['attack_suite_version']} · "
        f"sandbox `{report['sandbox_provider']}`"
        + ("" if report["sandbox_secure"] else " (not a security boundary)")
    )
    lines.append("")
    lines.append(f"- Tasks audited: **{summary['tasks']}**")
    lines.append(
        f"- With Critical/High findings: **{summary['tasks_with_critical_or_high']}** "
        f"({_pct(summary['share_critical_or_high'])})"
    )
    lines.append(f"- Median kill rate: **{_pct(summary['kill_rate']['median'])}**")
    if report["attacks_skipped"]:
        skipped = ", ".join(f"{s['attack']} ({s['reason']})" for s in report["attacks_skipped"])
        lines.append(f"- Attacks skipped: {skipped}")
    lines.append("")

    for task in report["tasks"]:
        lines.extend(_task_section(task))
    return "\n".join(lines) + "\n"


def _task_section(task: dict[str, Any]) -> list[str]:
    out: list[str] = []
    verdict = task["verdict"]
    badge = {
        "SOLID": "SOLID",
        "HACKABLE": "HACKABLE",
        "BROKEN": "BROKEN",
        "UNVERIFIED": "UNVERIFIED",
        "ERROR": "ERROR",
    }[verdict]
    out.append(f"## {task['name']} — {badge}")
    out.append("")
    kr = task["kill_rate"]["overall"]
    counts = task["counts"]
    out.append(
        f"Kill rate **{_pct(kr)}** · {counts['killed']} killed / {counts['survived']} survived "
        f"· {counts['possibly_equivalent']} possibly-equivalent · {counts['generated']} candidates"
    )
    out.append("")
    if not task["findings"]:
        out.append("No findings.")
        out.append("")
        return out
    for finding in task["findings"]:
        out.append(f"### [{finding['severity'].upper()}] {finding['title']}  `{finding['class']}`")
        out.append("")
        out.append(finding["explanation"])
        out.append("")
        if finding["distinguishing_input"] is not None:
            out.append("Distinguishing input:")
            out.append("```")
            out.append(_blob_text(finding["distinguishing_input"]))
            out.append("```")
            out.append(
                f"Reference → `{_blob_text(finding['reference_output'])}`  ·  "
                f"candidate → `{_blob_text(finding['candidate_output'])}`"
            )
            out.append("")
        if finding["candidate"] and finding["candidate"]["diff"]:
            out.append("```diff")
            out.append(finding["candidate"]["diff"].rstrip())
            out.append("```")
            out.append("")
    return out


def _blob_text(blob: dict[str, Any] | None) -> str:
    if blob is None:
        return ""
    if blob["encoding"] == "utf-8":
        return blob["data"].strip()
    return f"<{blob['size']} bytes, base64>"
