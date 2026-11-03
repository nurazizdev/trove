"""The `trove` command line."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console
from rich.table import Table

from trove_engine import toolchain
from trove_engine.config import get_settings, load_dotenv
from trove_engine.version import ATTACK_SUITE_VERSION, ENGINE_VERSION, REPORT_SCHEMA_VERSION

app = typer.Typer(
    name="trove",
    help="Trove attacks the graders of AI training tasks with provably wrong solutions, "
    "shows exactly what gets through, and writes the tests that close each gap.",
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_show_locals=False,
)

console = Console(highlight=False)
err_console = Console(stderr=True, highlight=False)

_STATUS_STYLE = {"OK": "bold green", "WARN": "bold yellow", "FAIL": "bold red", "INFO": "bold cyan"}


def _status(label: str) -> str:
    return f"[{_STATUS_STYLE[label]}]{label}[/]"


@app.callback()
def _root(
    env_file: Annotated[
        Path | None, typer.Option("--env-file", help="Load variables from this .env file first.")
    ] = None,
) -> None:
    load_dotenv(env_file)


def _register_commands() -> None:
    from trove_engine import cli_run

    cli_run.register(app)


@app.command()
def doctor() -> None:
    """Check Python, toolchains, Docker, gVisor, the sandbox provider, API keys, disk and versions."""
    from trove_engine.sandbox.select import explain_selection

    settings = get_settings()
    table = Table(title="trove doctor", show_lines=False, header_style="bold")
    table.add_column("Check", style="bold")
    table.add_column("Status")
    table.add_column("Details", overflow="fold")

    py_ok = sys.version_info[:2] in {(3, 12), (3, 13)}
    table.add_row(
        "Engine Python",
        _status("OK" if py_ok else "WARN"),
        f"{sys.version.split()[0]} at {sys.executable}" + ("" if py_ok else " (3.12 or 3.13 recommended)"),
    )
    table.add_row(
        "Versions",
        _status("INFO"),
        f"engine {ENGINE_VERSION} | attack suite {ATTACK_SUITE_VERSION} "
        f"| report schema {REPORT_SCHEMA_VERSION}",
    )

    for tool, needed_for in (
        (toolchain.find_python(), "Python tasks"),
        (toolchain.find_bash(), "terminal tasks and shell graders"),
        (toolchain.find_node(), "JavaScript/TypeScript tasks"),
        (toolchain.find_cxx(), "C++ tasks"),
    ):
        detail = (
            f"{tool.version or ''} {tool.path or ''}".strip()
            if tool.available
            else (tool.note or "not found")
        )
        table.add_row(
            f"{tool.name} ({needed_for})", _status("OK" if tool.available else "WARN"), detail or "found"
        )
    if toolchain.find_cxx().available:
        static = toolchain.cxx_static_supported()
        table.add_row(
            "C++ static linking",
            _status("OK" if static else "INFO"),
            "candidates link with -static" if static else "dynamic linking; toolchain bin dir stays on PATH",
        )

    docker = toolchain.find_docker()
    table.add_row(
        "Docker",
        _status("OK" if docker.available else "WARN"),
        f"server {docker.version}" if docker.available else f"{docker.note}. See docs/SETUP_WINDOWS.md.",
    )
    gvisor = toolchain.docker_has_gvisor() if docker.available else False
    table.add_row(
        "gVisor (runsc)",
        _status("OK" if gvisor else "INFO"),
        "available" if gvisor else "not available (optional; Linux/WSL2 only)",
    )

    selection = explain_selection(settings)
    table.add_row(
        "Sandbox provider",
        _status("OK" if selection.secure else "WARN"),
        f"{selection.provider}: {selection.reason}",
    )

    if settings.anthropic_configured and settings.max_cost_usd > 0:
        llm_status, llm_detail = (
            "OK",
            f"ANTHROPIC_API_KEY set; spend cap ${settings.max_cost_usd:.2f} per run (needs the "
            "'anthropic' extra). The tamper agent (D) is not implemented.",
        )
    elif settings.anthropic_configured:
        llm_status, llm_detail = (
            "WARN",
            "ANTHROPIC_API_KEY set but TROVE_MAX_COST_USD is 0; the plausible-wrong attack (B) stays "
            "off until you set a cap. The tamper agent (D) is not implemented.",
        )
    else:
        llm_status, llm_detail = (
            "INFO",
            "ANTHROPIC_API_KEY not set; the plausible-wrong attack (B) is skipped. The tamper agent "
            "(D) is not implemented, so a key does not enable it.",
        )
    table.add_row("LLM attack (B)", _status(llm_status), llm_detail)
    table.add_row(
        "Cloud sandbox (E2B)",
        _status("OK" if settings.e2b_configured else "INFO"),
        "E2B_API_KEY set (experimental)" if settings.e2b_configured else "E2B_API_KEY not set (optional)",
    )

    usage = shutil.disk_usage(Path.cwd())
    free_gb = usage.free / 1e9
    table.add_row(
        "Disk",
        _status("OK" if free_gb > 5 else "WARN"),
        f"{free_gb:.1f} GB free on the working directory's drive",
    )
    table.add_row("Hosted API", _status("INFO"), settings.api_url)
    console.print(table)
    if os.environ.get("ANTHROPIC_API_KEY"):
        console.print("API keys stay in the orchestrator; they are never passed into a sandbox.")


_register_commands()


def main() -> None:
    app()


if __name__ == "__main__":
    main()
