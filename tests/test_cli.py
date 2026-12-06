"""Smoke tests for the CLI entry point."""

from typer.testing import CliRunner

from faultline import __version__
from faultline.cli import app

runner = CliRunner()


def test_help_lists_commands() -> None:
    result = runner.invoke(app, ["--help"])

    assert result.exit_code == 0
    for command in ("init", "run", "diff"):
        assert command in result.output


def test_version() -> None:
    result = runner.invoke(app, ["--version"])

    assert result.exit_code == 0
    assert __version__ in result.output
