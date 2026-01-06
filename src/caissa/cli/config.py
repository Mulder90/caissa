"""Configuration CLI commands for Caissa."""

from pathlib import Path

import httpx
import typer
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich.table import Table

from caissa.core.config import CaissaConfig, get_config
from caissa.persistence.database import init_database

app = typer.Typer()
console = Console()


@app.command("show")
def show_config() -> None:
    """Show current configuration."""
    config = get_config()

    table = Table(title="Caissa Configuration", show_header=True)
    table.add_column("Section", style="cyan")
    table.add_column("Key", style="green")
    table.add_column("Value", style="yellow")

    # Lichess settings
    table.add_row("lichess", "username", config.lichess.username or "(not set)")
    table.add_row("lichess", "token", "****" if config.lichess.token else "(not set)")
    table.add_row(
        "lichess",
        "default_time_controls",
        ", ".join(config.lichess.default_time_controls),
    )
    table.add_row("lichess", "rated_only", str(config.lichess.rated_only))

    # Stockfish settings
    sf_path = config.stockfish.find_stockfish()
    table.add_row(
        "stockfish",
        "path",
        str(sf_path) if sf_path else "[red](not found)[/red]",
    )
    table.add_row("stockfish", "depth", str(config.stockfish.depth))
    table.add_row("stockfish", "threads", str(config.stockfish.threads))

    # Analysis settings
    table.add_row("analysis", "inaccuracy_threshold", f"{config.analysis.inaccuracy_threshold} cp")
    table.add_row("analysis", "mistake_threshold", f"{config.analysis.mistake_threshold} cp")
    table.add_row("analysis", "blunder_threshold", f"{config.analysis.blunder_threshold} cp")
    table.add_row("analysis", "time_trouble_seconds", f"{config.analysis.time_trouble_seconds}s")

    # Database
    table.add_row("database", "path", config.database.path)

    # Books
    book_path = Path(config.books.path)
    book_status = "[green]exists[/green]" if book_path.exists() else "[red]missing[/red]"
    table.add_row("books", "path", f"{config.books.path} ({book_status})")

    console.print(table)
    console.print(f"\n[dim]Config file: {CaissaConfig.get_config_path()}[/dim]")


@app.command("set")
def set_config(
    key: str = typer.Argument(
        ..., help="Config key in format section.key (e.g., lichess.username)"
    ),
    value: str = typer.Argument(..., help="Value to set"),
) -> None:
    """Set a configuration value."""
    config = get_config()

    parts = key.split(".")
    if len(parts) != 2:
        console.print("[red]Error: Key must be in format section.key[/red]")
        raise typer.Exit(1)

    section, setting = parts

    if not hasattr(config, section):
        console.print(f"[red]Error: Unknown section '{section}'[/red]")
        raise typer.Exit(1)

    section_obj = getattr(config, section)
    if not hasattr(section_obj, setting):
        console.print(f"[red]Error: Unknown setting '{setting}' in section '{section}'[/red]")
        raise typer.Exit(1)

    # Handle type conversion
    current_value = getattr(section_obj, setting)
    if isinstance(current_value, bool):
        value = value.lower() in ("true", "1", "yes")
    elif isinstance(current_value, int):
        value = int(value)
    elif isinstance(current_value, list):
        value = [v.strip() for v in value.split(",")]

    setattr(section_obj, setting, value)
    config.save()

    console.print(f"[green]Set {key} = {value}[/green]")


@app.command("path")
def show_path() -> None:
    """Show configuration file path."""
    console.print(CaissaConfig.get_config_path())


def run_init() -> None:
    """Run the initialization process."""
    console.print(Panel.fit("[bold cyan]Caissa Initialization[/bold cyan]"))

    config = get_config()
    config.ensure_directories()

    # Step 1: Database
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task("Initializing database...", total=None)
        init_database()
        progress.update(task, description="[green]Database initialized[/green]")

    # Step 2: Check Stockfish
    console.print()
    sf_path = config.stockfish.find_stockfish()
    if sf_path:
        console.print(f"[green]Stockfish found:[/green] {sf_path}")
    else:
        console.print("[yellow]Warning: Stockfish not found.[/yellow]")
        console.print("Install Stockfish and set the path with:")
        console.print("  [cyan]caissa config set stockfish.path /path/to/stockfish[/cyan]")

    # Step 3: Download opening book
    console.print()
    book_path = Path(config.books.path)
    if book_path.exists():
        console.print(f"[green]Opening book exists:[/green] {book_path}")
    else:
        console.print("Downloading opening book (gm2600.bin)...")
        try:
            download_opening_book(config.books.download_url, book_path)
            console.print(f"[green]Downloaded:[/green] {book_path}")
        except Exception as e:
            console.print(f"[yellow]Warning: Could not download opening book: {e}[/yellow]")
            console.print("You can download it manually from:")
            console.print(f"  [cyan]{config.books.download_url}[/cyan]")

    # Step 4: Lichess username
    console.print()
    if config.lichess.username:
        console.print(f"[green]Lichess username:[/green] {config.lichess.username}")
    else:
        username = typer.prompt("Enter your Lichess username", default="")
        if username:
            config.lichess.username = username
            config.save()
            console.print(f"[green]Saved username:[/green] {username}")
        else:
            console.print("[yellow]No username set. Set it later with:[/yellow]")
            console.print("  [cyan]caissa config set lichess.username YOUR_USERNAME[/cyan]")

    # Summary
    console.print()
    console.print(Panel.fit("[bold green]Initialization complete![/bold green]"))
    console.print("\nNext steps:")
    console.print("  1. [cyan]caissa fetch <username>[/cyan] - Fetch your games")
    console.print("  2. [cyan]caissa analyze[/cyan] - Analyze games with Stockfish")
    console.print("  3. [cyan]caissa report summary[/cyan] - View your weakness patterns")


def download_opening_book(url: str, dest: Path) -> None:
    """Download an opening book file."""
    dest.parent.mkdir(parents=True, exist_ok=True)

    with httpx.stream("GET", url, follow_redirects=True) as response:
        response.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in response.iter_bytes():
                f.write(chunk)
