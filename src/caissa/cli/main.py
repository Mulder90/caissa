"""Main CLI entry point for Caissa."""

import typer
from rich.console import Console

from caissa import __version__

app = typer.Typer(
    name="caissa",
    help="Chess weakness analyzer - identify and understand your mistakes",
    no_args_is_help=True,
)
console = Console()


def version_callback(value: bool) -> None:
    """Print version and exit."""
    if value:
        console.print(f"caissa version {__version__}")
        raise typer.Exit()


@app.callback()
def main(
    version: bool = typer.Option(
        None,
        "--version",
        "-v",
        callback=version_callback,
        is_eager=True,
        help="Show version and exit.",
    ),
) -> None:
    """Caissa - Chess weakness analyzer.

    Analyze your Lichess games to identify recurring mistake patterns
    and generate coaching insights.
    """
    pass


# Import and register subcommands (must be after app definition to avoid circular imports)
from caissa.cli.analyze import app as analyze_app  # noqa: E402
from caissa.cli.config import app as config_app  # noqa: E402
from caissa.cli.fetch import app as fetch_app  # noqa: E402
from caissa.cli.report import app as report_app  # noqa: E402

app.add_typer(config_app, name="config", help="Manage configuration")
app.add_typer(fetch_app, name="fetch", help="Fetch games from Lichess")
app.add_typer(analyze_app, name="analyze", help="Analyze games with Stockfish")
app.add_typer(report_app, name="report", help="Generate reports")


@app.command()
def init() -> None:
    """Initialize Caissa: setup config, database, and download opening book."""
    from caissa.cli.config import run_init

    run_init()


@app.command()
def tui() -> None:
    """Launch interactive TUI for browsing games and patterns."""
    from caissa.tui.app import CaissaApp

    tui_app = CaissaApp()
    tui_app.run()


if __name__ == "__main__":
    app()
