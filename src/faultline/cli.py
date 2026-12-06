"""Typer commands (init, run, diff) and Rich terminal tables."""

import typer

from faultline import __version__

app = typer.Typer(
    help=f"Regression testing for RAG and AI agent pipelines. Version: {__version__}",
    no_args_is_help=True,
)


def _version_callback(value: bool) -> None:
    if value:
        typer.echo(f"faultline {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        False,
        "--version",
        "-V",
        callback=_version_callback,
        is_eager=True,
        help="Show the version and exit.",
    ),
) -> None:
    """Regression testing for RAG and AI agent pipelines."""


@app.command()
def init() -> None:
    """Create a starter faultline.yaml and sample cases.json."""
    raise NotImplementedError


@app.command()
def run(
    tag: str = typer.Option(..., help="Label for this run, e.g. 'baseline'."),
    target: str | None = typer.Option(
        None, help="Pipeline to test, e.g. 'examples/broken_rag.py:query'."
    ),
    cases: str = typer.Option("cases.json", help="Path to the test cases file."),
) -> None:
    """Run every test case against the target pipeline and save a snapshot."""
    raise NotImplementedError


@app.command()
def diff(run_a: str, run_b: str) -> None:
    """Compare two saved runs. Exits with code 1 if any case regressed."""
    raise NotImplementedError


if __name__ == "__main__":
    app()
