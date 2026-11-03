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


def ctx_api_url() -> str:
    from trove_engine.config import get_settings

    return get_settings().api_url


def _now_iso() -> str:
    return datetime.now(UTC).isoformat()


def register(app: typer.Typer) -> None:
    app.command()(check)
    app.command()(fix)
    app.command()(report)
    app.command()(init)
    app.command()(certify)
    app.command()(login)
    app.command()(submit)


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
    out: Annotated[
        Path | None,
        typer.Option("--out", help="Apply into a COPY of the task here, leaving the original untouched."),
    ] = None,
    preset: Annotated[str, typer.Option(help="quick|standard|deep")] = "standard",
    sandbox: Annotated[str | None, typer.Option(help="docker|local|cloud")] = None,
    unsafe_local: Annotated[bool, typer.Option("--unsafe-local")] = False,
    seed: Annotated[int, typer.Option(help="Deterministic run seed.")] = 0,
) -> None:
    """Propose the minimal set of new tests that rejects every survivor; --apply writes them in.

    With --out, the fix is applied to a copy at that path and the original is left unchanged — the
    safe way to try the fix on a task you do not want to modify (e.g. a bundled example)."""
    import shutil

    from trove_engine.adapters.native import load_task
    from trove_engine.fixer.augment import emit_native_patch
    from trove_engine.orchestrator import build_engine_context, run_task
    from trove_engine.scoring import kill_rate

    if not (path / "task.yaml").is_file():
        raise typer.BadParameter(f"{path} is not a native task folder (no task.yaml)")
    # If --out is given, operate on a fresh copy so the original is never modified. The copy is a
    # scratch directory, so an existing one is replaced (keeps the command rehearsable).
    target_dir = path
    if out is not None:
        if out.resolve() == path.resolve():
            raise typer.BadParameter("--out must be a different directory from the task")
        if out.exists():
            shutil.rmtree(out)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(path, out)
        target_dir = out
        console.print(f"Working on a copy at {out} (original left untouched).")
    path = target_dir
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
    console.print(f"[bold green]Applied[/] {len(patch)} file(s) to {path}. Re-auditing...")
    # Re-audit from a fresh load so the new tests are included, and write the post-fix report into
    # <path>/trove-report so a subsequent `trove certify` signs the FIXED result, not the pre-fix one.
    task2 = load_task(path)
    result2 = run_task(task2, config, ctx)
    after = kill_rate([r for r in result2.results if r.candidate.id != "R"])
    _write_post_fix_report([result2], path / "trove-report", ctx, preset, seed)
    console.print(
        f"Kill rate: {_pct(before)} -> {_pct(after)}  ·  verdict {result.verdict} -> {result2.verdict}"
    )
    console.print(f"Post-fix report: {path / 'trove-report' / 'report.json'}")


def _write_post_fix_report(results: list[TaskResult], out: Path, ctx: Any, preset: str, seed: int) -> None:
    from trove_engine.report import render_markdown
    from trove_engine.report.build import build_report, write_report
    from trove_engine.report.html import render_html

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
        duration_s=sum(r.duration_s for r in results),
        attacks_run=[a for r in results for a in r.attacks_run],
        attacks_skipped=_skipped(results),
        label=results[0].task.name if results else "fixed",
    )
    out.mkdir(parents=True, exist_ok=True)
    write_report(report, out / "report.json")
    (out / "report.md").write_text(render_markdown(report), encoding="utf-8")
    (out / "report.html").write_text(render_html(report), encoding="utf-8")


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


def certify(
    target: Annotated[str, typer.Argument(help="A run_id (hosted mode) or a path to a report.json.")],
    out: Annotated[Path, typer.Option("--out", help="Where to write the certificate JSON.")] = Path(
        "./trove-certificate.json"
    ),
    validity_days: Annotated[int, typer.Option(help="Certificate validity window.")] = 180,
) -> None:
    """Issue a signed Ed25519 certificate for a report. Locally this signs a report.json with the
    dev key; with a hosted run_id and credentials it requests one from the server."""
    import os
    import uuid as _uuid
    from datetime import datetime

    from trove_engine.certify import build_payload, load_or_create_dev_key, public_key_jwk, sign_payload

    report_path = Path(target)
    if not report_path.is_file():
        err.print(
            f"[yellow]Hosted certification for run {target!r} needs `trove login` and a running server. "
            "Pass a path to a report.json to certify locally.[/]"
        )
        raise typer.Exit(2)
    report = json.loads(report_path.read_text(encoding="utf-8"))
    private, key_id = load_or_create_dev_key()
    public_id = "cert_" + _uuid.uuid4().hex[:16]
    payload = build_payload(
        public_id=public_id,
        report=report,
        issued_at=datetime.now(UTC),
        validity_days=validity_days,
        key_id=key_id,
    )
    cert = sign_payload(payload, private)
    out.write_text(json.dumps(cert.to_dict(), indent=2), encoding="utf-8")
    # Also write to the local certificate store and publish the key, so `/verify/<id>` and
    # `/.well-known/trove-keys.json` resolve this certificate. The hosted platform uses its database.
    data_dir = Path(os.environ.get("TROVE_DATA_DIR", ".data"))
    store = data_dir / "certificates"
    store.mkdir(parents=True, exist_ok=True)
    (store / f"{public_id}.json").write_text(json.dumps(cert.to_dict(), indent=2), encoding="utf-8")
    keys_path = data_dir / "trove-keys.json"
    keys_path.write_text(
        json.dumps({"keys": [public_key_jwk(private.public_key(), key_id)]}, indent=2), encoding="utf-8"
    )
    console.print(f"[bold green]Issued[/] certificate {public_id}")
    verdicts = payload.result.get("verdicts", {})
    console.print(
        f"  tasks: {len(payload.tasks)} · verdicts: {verdicts} · preset: {payload.budget_preset} "
        f"· sandbox: {payload.sandbox_provider}"
    )
    console.print(f"  scope tested: {', '.join(payload.scope['tested']) or 'none'}")
    if payload.scope["not_tested"]:
        console.print(f"  [yellow]not tested: {'; '.join(payload.scope['not_tested'])}[/]")
    console.print(f"  written to {out} and {store / f'{public_id}.json'}")
    console.print(f"  verify at {ctx_api_url()}/verify/{public_id}")


def login(
    url: Annotated[
        str | None, typer.Option("--url", help="Hosted server URL (default: TROVE_API_URL).")
    ] = None,
) -> None:
    """Sign in to the hosted platform (local server at http://localhost:3000 by default)."""
    from trove_engine.config import get_settings

    settings = get_settings()
    target = url or settings.api_url
    console.print(f"Hosted mode targets [bold]{target}[/].")
    console.print(
        "Create an API key in the dashboard under Settings → API keys, then set [bold]TROVE_API_KEY[/] "
        "(or run this command in a session where it is set). Browser-based device login is wired with the "
        "hosted platform."
    )


def submit(
    path: Annotated[Path, typer.Argument(help="A task or dataset to upload and run on the hosted platform.")],
    project: Annotated[str | None, typer.Option("--project", help="Target project id or slug.")] = None,
    preset: Annotated[str, typer.Option(help="quick|standard|deep")] = "standard",
) -> None:
    """Submit a task to the hosted platform and follow the run to its certificate.

    Against the local dev server (`pnpm dev`) this submits a bundled first-party task by path, which
    the worker runs and certifies. A hosted deployment uploads arbitrary tasks, which are untrusted
    and run under Docker; the run API is dev-only until auth ships.
    """
    import os

    import httpx

    base = ctx_api_url().rstrip("/")
    key = os.environ.get("TROVE_API_KEY", "").strip()
    headers = {"x-api-key": key} if key else {}
    try:
        resp = httpx.post(
            f"{base}/api/v1/runs",
            json={"taskPath": str(path), "preset": preset, "project": project},
            headers=headers,
            timeout=30.0,
        )
    except httpx.HTTPError as exc:
        err.print(f"[red]Could not reach the server at {base}: {exc}[/] (start it with `pnpm dev`).")
        raise typer.Exit(1) from exc
    if resp.status_code == 404:
        err.print(
            "[yellow]The run API is dev-only until auth ships. Start the local server with "
            "`pnpm dev` and submit a bundled task under examples/.[/]"
        )
        raise typer.Exit(2)
    if resp.status_code >= 300:
        err.print(f"[red]Submit failed ({resp.status_code}): {resp.text}[/]")
        raise typer.Exit(1)
    run_id = resp.json()["id"]
    console.print(f"Run [bold]{run_id}[/] queued  ·  {base}/runs/{run_id}")
    console.print("Waiting for the worker ...")
    terminal = {"succeeded", "failed", "blocked", "canceled"}
    for _ in range(150):
        time.sleep(2)
        try:
            status_resp = httpx.get(f"{base}/api/v1/runs/{run_id}", headers=headers, timeout=30.0)
        except httpx.HTTPError:
            continue
        if status_resp.status_code != 200:
            continue
        info = status_resp.json()
        if info["status"] in terminal:
            if info["status"] == "succeeded":
                console.print(
                    f"[green]{info.get('verdict')}[/] · kill rate {(info.get('killRate') or 0) * 100:.0f}%"
                )
                if info.get("publicCertId"):
                    console.print(f"Certificate: {base}/verify/{info['publicCertId']}")
            else:
                err.print(f"[yellow]Run {info['status']}: {info.get('error') or ''}[/]")
            return
    err.print("[yellow]Timed out waiting for the run; check the run page above.[/]")
