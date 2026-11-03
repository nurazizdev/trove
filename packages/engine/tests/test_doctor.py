from typer.testing import CliRunner

from trove_engine.cli import app


def test_doctor_runs_and_reports_sandbox() -> None:
    result = CliRunner().invoke(app, ["doctor"])
    assert result.exit_code == 0, result.output
    assert "Sandbox provider" in result.output
    assert "LLM attacks" in result.output


def test_toolchain_never_returns_wsl_launcher() -> None:
    from trove_engine.toolchain import find_bash

    bash = find_bash()
    if bash.path:
        assert not bash.path.lower().replace("/", "\\").endswith(r"\system32\bash.exe")
