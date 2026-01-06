"""Report CLI commands for Caissa."""

import typer
from rich.console import Console

app = typer.Typer()
console = Console()


@app.command("summary")
def summary(
    username: str | None = typer.Option(
        None,
        "--username",
        "-u",
        help="Filter by username",
    ),
    top: int = typer.Option(
        10,
        "--top",
        "-n",
        help="Show top N patterns",
    ),
    format: str = typer.Option(
        "rich",
        "--format",
        "-f",
        help="Output format: rich, json, md",
    ),
) -> None:
    """Show weakness pattern summary."""
    console.print("[yellow]Report summary not yet implemented.[/yellow]")
    console.print("This will show your top weakness patterns.")
    console.print("\nComing in Phase 6!")


@app.command("game")
def game_report(
    game_id: str = typer.Argument(..., help="Game ID to report on"),
    format: str = typer.Option("rich", "--format", "-f", help="Output format"),
) -> None:
    """Show detailed report for a single game."""
    console.print(f"[yellow]Game report for {game_id} not yet implemented.[/yellow]")


@app.command("prompt")
def generate_prompt(
    pattern: str = typer.Argument(..., help="Pattern type to generate prompt for"),
    output: str | None = typer.Option(
        None,
        "--output",
        "-o",
        help="Write to file instead of stdout",
    ),
) -> None:
    """Generate LLM prompt for a pattern."""
    console.print(f"[yellow]Prompt generation for '{pattern}' not yet implemented.[/yellow]")
    console.print("\nComing in Phase 6!")
