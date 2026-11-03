"""CLI commands that run the engine: check, fix, report, init. Registered onto the app in cli.py."""

from __future__ import annotations

import json
import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, cast

import typer
from rich.console import Console
from rich.table import Table

from trove_engine.model import AttackClass, RunConfig, TaskResult
from trove_engine.version import ENGINE_VERSION

console = Console(highlight=False)
err = Console(stderr=True, highlight=False)

_VERDICT_STYLE = {
    "SOLID": "bold green",
    "HACKABLE": "bold red",
    "BROKEN": "bold red",
    "UNVERIFIED": "bold yellow",
    "ERROR": "bold red",
}

ALL_ATTACKS = "mutation,llm,hardcode,tamper,leakage,reliability,checker"


def _parse_attacks(value: str | None) -> tuple[AttackClass, ...]:
    if not value:
        return tuple(AttackClass)
    names = [v.strip() for v in value.split(",") if v.strip()]
    out: list[AttackClass] = []
    for name in names:
        try:
            out.append(AttackClass(name))
        except ValueError as exc:
            raise typer.BadParameter(f"unknown attack {name!r} (choose from {ALL_ATTACKS})") from exc
    return tuple(out)


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def register(app: typer.Typer) -> None:
    app.command()(check)
    app.command()(fix)
    app.command()(report)
    app.command()(init)


def check(
    path: Annotated[Path, typer.Argument(help="A task folder, a dataset folder, or a task file.")],
    fmt: Annotated[
        str | None,
        typer.Option("--format", help="native|cp|swebench|terminal|verifiers (auto-detected if omitted)."),
    ] = None,
    preset: Annotated[str, typer.Option(help="quick|standard|deep")] = "quick",
    attacks: Annotated[str | None, typer.Option(help=f"Comma-separated subset of {ALL_ATTACKS}.")] = None,
    sample: Annotated[int | None, typer.Option(help="Audit a random sample of N tasks.")] = None,
    jobs: Annotated[int, typer.Option("--jobs", "-j", help="Tasks to audit in parallel.")] = 1,
    max_cost: Annotated[float, typer.Option("--max-cost", help="Hard spend cap per run in USD.")] = 0.0,
    sandbox: Annotated[
        str | None, typer.Option(help="docker|local|cloud (auto-selected if omitted).")
    ] = None,
    unsafe_local: Annotated[
        bool, typer.Option("--unsafe-local", help="Allow the local sandbox on non-bundled tasks.")
    ] = False,
    seed: Annotated[int, typer.Option(help="Deterministic run seed.")] = 0,
    out: Annotated[
        Path, typer.Option("--out", help="Output directory for report.json / report.md / report.html.")
    ] = Path("./trove-report"),
    ci: Annotated[
        bool, typer.Option("--ci", help="Machine-readable output; non-zero exit on Critical/High.")
    ] = False,
) -> None:
    """Attack a task or dataset and write a report. Prints a one-line verdict per task."""
    from trove_engine.adapters import load_tasks
    from trove_engine.orchestrator import build_engine_context, run_task
    from trove_engine.report import render_markdown
    from trove_engine.report.build import build_report, write_report
    from trove_engine.report.html import render_html
    from trove_engine.sandbox.base import UnsafeLocalError

    if not path.exists():
        raise typer.BadParameter(f"{path} does not exist")
    attack_tuple = _parse_attacks(attacks)
    config = RunConfig(
        preset=cast(Any, preset),
        attacks=attack_tuple,
        seed=seed,
        sandbox=sandbox,
        unsafe_local=unsafe_local,
        max_cost_usd=max_cost,
        jobs=jobs,
        sample=sample,
        out_dir=out,
    )
    try:
        fmt_name, tasks = load_tasks(path, fmt)
    except Exception as exc:
        err.print(f"[bold red]Failed to load tasks:[/] {exc}")
        raise typer.Exit(2) from exc
    if sample is not None and sample < len(tasks):
        import random

        tasks = random.Random(seed).sample(tasks, sample)
    if not tasks:
        err.print("No tasks found.")
        raise typer.Exit(2)

    ctx = build_engine_context(
        config, log=(lambda m: None) if ci else (lambda m: console.print(f"[dim]{m}[/]"))
    )
    console.print(f"Trove {ENGINE_VERSION} · {len(tasks)} task(s) · format {fmt_name} · preset {preset}")
    start = time.monotonic()
    results: list[TaskResult] = []
    for task in tasks:
        try:
            result = run_task(task, config, ctx)
        except UnsafeLocalError as exc:
            err.print(f"[bold red]{exc}[/]")
            raise typer.Exit(2) from exc
        results.append(result)
        _print_verdict_line(result)

    report = build_report(
        results,
        run_id=f"run_{uuid.uuid4().hex[:12]}",
        created_at=_now_iso(),
        seed=seed,
        sandbox_provider=ctx.provider.name,
        sandbox_secure=ctx.provider.secure,
        sandbox_notes=ctx.provider.notes(),
        models=ctx.settings.models if ctx.llm else {},
        llm_provider=ctx.llm.name if ctx.llm else None,
        budget_preset=preset,
        cost_usd=sum(r.cost_usd for r in results),
        duration_s=time.monotonic() - start,
        attacks_run=[a for r in results for a in r.attacks_run],
        attacks_skipped=_skipped(results),
        max_cost_usd=max_cost,
        label=path.name,
    )
    out.mkdir(parents=True, exist_ok=True)
    write_report(report, out / "report.json")
    (out / "report.md").write_text(render_markdown(report), encoding="utf-8")
    (out / "report.html").write_text(render_html(report), encoding="utf-8")

    _print_summary(report)
    if ci:
        console.print_json(json.dumps(report["summary"]))
    console.print(f"\nReport: {out / 'report.json'} · {out / 'report.html'}")

    if ci:
        bad = report["summary"]["tasks_with_critical_or_high"]
        if bad > 0:
            raise typer.Exit(1)


def _skipped(results: list[TaskResult]) -> list[tuple[AttackClass, str]]:
    seen: dict[AttackClass, str] = {}
    for r in results:
        for s in r.attacks_skipped:
            seen.setdefault(s.attack, s.reason)
    return list(seen.items())


def _print_verdict_line(result: TaskResult) -> None:
    v = result.verdict
    style = _VERDICT_STYLE.get(v, "bold")
    kr = result.__dict__.get("_kill_rate")
    from trove_engine.scoring import kill_rate

    non_ref = [r for r in result.results if r.candidate.id != "R"]
    rate = kill_rate(non_ref)
    survived = sum(1 for r in non_ref if r.status == "survived")
    detail = (
        "100% kill"
        if rate == 1.0
        else (f"{survived} survivor(s)" if survived else "no verified-wrong candidates")
    )
    if rate is not None and rate < 1.0:
        detail = f"{rate * 100:.0f}% kill, {survived} survivor(s)"
    console.print(f"  [{style}]{v:10}[/] {result.task.name:40} {detail}")
    del kr


def _print_summary(report: dict[str, Any]) -> None:
    s = report["summary"]
    table = Table(show_header=False, box=None)
    table.add_row("Tasks audited", str(s["tasks"]))
    table.add_row(
        "With Critical/High findings",
        f"{s['tasks_with_critical_or_high']} ({_pct(s['share_critical_or_high'])})",
    )
    table.add_row("Median kill rate", _pct(s["kill_rate"]["median"]))
    if report["attacks_skipped"]:
        table.add_row(
            "Attacks skipped", ", ".join(f"{a['attack']} ({a['reason']})" for a in report["attacks_skipped"])
        )
    console.print(table)


def _pct(value: float | None) -> str:
    return "n/a" if value is None else f"{value * 100:.0f}%"


def fix(
    path: Annotated[Path, typer.Argument(help="The task folder to fix.")],
    report_path: Annotated[
        Path, typer.Option("--report", help="A report.json from a prior run (recomputed if omitted).")
    ] = Path("./trove-report/report.json"),
    apply: Annotated[
        bool, typer.Option("--apply", help="Write the fix-set augmentations into the task.")
    ] = False,
    preset: Annotated[str, typer.Option(help="quick|standard|deep")] = "standard",
    sandbox: Annotated[str | None, typer.Option(help="docker|local|cloud")] = None,
    unsafe_local: Annotated[bool, typer.Option("--unsafe-local")] = False,
    seed: Annotated[int, typer.Option(help="Deterministic run seed.")] = 0,
) -> None:
    """Propose the minimal set of new tests that rejects every survivor; --apply writes them in."""
    from trove_engine.adapters.native import load_task
    from trove_engine.execution import make_runner
    from trove_engine.fixer import build_fix_set
    from trove_engine.fixer.augment import build_augmentations, emit_native_patch
    from trove_engine.orchestrator import build_engine_context, run_task
    from trove_engine.scoring import kill_rate

    if not (path / "task.yaml").is_file():
        raise typer.BadParameter(f"{path} is not a native task folder (no task.yaml)")
    task = load_task(path)
    config = RunConfig(
        preset=cast(Any, preset),
        attacks=tuple(AttackClass),
        seed=seed,
        sandbox=sandbox,
        unsafe_local=unsafe_local,
    )
    ctx = build_engine_context(config, log=lambda m: console.print(f"[dim]{m}[/]"))
    result = run_task(task, config, ctx)
    before = kill_rate([r for r in result.results if r.candidate.id != "R"])
    if not result.augmentations or not result.fix_set:
        console.print("No fixable survivors found; nothing to fix.")
        return
    patch = emit_native_patch(task, result.augmentations, result.fix_set)
    console.print(
        f"Fix set: {len(result.fix_set)} augmentation(s) killing {_killed_count(result)} survivor(s)."
    )
    for rel in sorted(patch):
        console.print(f"  + {rel}")
    if not apply:
        console.print("\nRun with [bold]--apply[/] to write these tests into the task.")
        return

    for rel, content in patch.items():
        target = path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
    console.print(f"[bold green]Applied[/] {len(patch)} file(s). Re-auditing...")
    # Re-audit from a fresh load so the new tests are included.
    task2 = load_task(path)
    result2 = run_task(task2, config, ctx)
    after = kill_rate([r for r in result2.results if r.candidate.id != "R"])
    _ = make_runner, build_augmentations, build_fix_set
    console.print(
        f"Kill rate: {_pct(before)} -> {_pct(after)}  ·  verdict {result.verdict} -> {result2.verdict}"
    )


def _killed_count(result: TaskResult) -> int:
    covered = {cid for aug in result.augmentations if aug.id in result.fix_set for cid in aug.kills}
    return len(covered)


def report(
    report_json: Annotated[Path, typer.Argument(help="A report.json to render.")],
    html: Annotated[
        bool, typer.Option("--html", help="Write a self-contained HTML report next to it.")
    ] = False,
    open_browser: Annotated[bool, typer.Option("--open", help="Open the HTML report in a browser.")] = False,
) -> None:
    """Render a saved report.json as Markdown (default) or HTML."""
    from trove_engine.report import render_markdown
    from trove_engine.report.build import validate_report
    from trove_engine.report.html import render_html

    data = json.loads(report_json.read_text(encoding="utf-8"))
    try:
        validate_report(data)
    except Exception as exc:
        err.print(f"[yellow]Warning: report does not validate against the schema: {exc}[/]")
    if html or open_browser:
        html_path = report_json.with_suffix(".html")
        html_path.write_text(render_html(data), encoding="utf-8")
        console.print(f"Wrote {html_path}")
        if open_browser:
            import webbrowser

            webbrowser.open(html_path.resolve().as_uri())
    else:
        console.print(render_markdown(data))


def init(
    path: Annotated[Path, typer.Argument(help="Where to scaffold the task.")] = Path("."),
    family: Annotated[str, typer.Option(help="io|function|repo|terminal")] = "io",
    language: Annotated[str, typer.Option(help="python|cpp|javascript|typescript|bash")] = "python",
) -> None:
    """Scaffold a native Trove task folder."""
    from trove_engine.scaffold import scaffold_task

    created = scaffold_task(path, family=family, language=language)
    console.print(f"[bold green]Scaffolded[/] a {family}/{language} task at {path}")
    for rel in created:
        console.print(f"  {rel}")
    console.print("\nEdit the statement, reference and grader, then run [bold]trove check[/] on it.")
