"""Fetch CLI commands for Caissa."""

from datetime import datetime

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn

from caissa.core.config import get_config
from caissa.ingestion.lichess import LichessClient
from caissa.persistence.database import init_database
from caissa.persistence.repository import GameRepository

app = typer.Typer()
console = Console()


TIME_CONTROL_CHOICES = ["bullet", "blitz", "rapid", "classical", "all"]


@app.command("games")
def fetch_games(
    username: str | None = typer.Argument(
        None,
        help="Lichess username to fetch games for (uses config if not provided)",
    ),
    since: str | None = typer.Option(
        None,
        "--since",
        "-s",
        help="Fetch games played after this date (YYYY-MM-DD)",
    ),
    until: str | None = typer.Option(
        None,
        "--until",
        "-u",
        help="Fetch games played before this date (YYYY-MM-DD)",
    ),
    max_games: int = typer.Option(
        100,
        "--max",
        "-m",
        help="Maximum number of games to fetch",
    ),
    time_control: str = typer.Option(
        "all",
        "--time-control",
        "-t",
        help="Time control category to fetch",
    ),
    rated_only: bool = typer.Option(
        True,
        "--rated/--all-games",
        help="Fetch only rated games",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Re-fetch games that already exist in database",
    ),
) -> None:
    """Fetch games from Lichess for a user."""
    config = get_config()

    # Use provided username or fall back to config
    target_username = username or config.lichess.username
    if not target_username:
        console.print("[red]Error: No username provided.[/red]")
        console.print(
            "Provide a username or set it with: caissa config set lichess.username YOUR_NAME"
        )
        raise typer.Exit(1)

    # Validate time control
    if time_control not in TIME_CONTROL_CHOICES:
        console.print(f"[red]Error: Invalid time control '{time_control}'[/red]")
        console.print(f"Valid choices: {', '.join(TIME_CONTROL_CHOICES)}")
        raise typer.Exit(1)

    # Parse dates
    since_date = None
    until_date = None
    if since:
        try:
            since_date = datetime.strptime(since, "%Y-%m-%d")
        except ValueError:
            console.print("[red]Error: Invalid date format for --since. Use YYYY-MM-DD[/red]")
            raise typer.Exit(1)

    if until:
        try:
            until_date = datetime.strptime(until, "%Y-%m-%d")
        except ValueError:
            console.print("[red]Error: Invalid date format for --until. Use YYYY-MM-DD[/red]")
            raise typer.Exit(1)

    # Initialize database
    init_database()
    repo = GameRepository()

    # Determine time controls to fetch
    if time_control == "all":
        time_controls = None
    else:
        time_controls = [time_control]

    console.print(f"[cyan]Fetching games for {target_username}...[/cyan]")

    client = LichessClient(token=config.lichess.token)

    fetched = 0
    skipped = 0
    errors = 0

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TaskProgressColumn(),
        console=console,
    ) as progress:
        task = progress.add_task("Fetching games...", total=max_games)

        try:
            for game in client.fetch_user_games(
                username=target_username,
                since=since_date,
                until=until_date,
                max_games=max_games,
                time_controls=time_controls,
                rated_only=rated_only,
            ):
                # Check if game already exists
                if not force and repo.exists(game.id):
                    skipped += 1
                    progress.update(task, advance=1, description=f"Skipped {skipped} existing")
                    continue

                try:
                    repo.save(game)
                    fetched += 1
                    progress.update(task, advance=1, description=f"Fetched {fetched} games")
                except Exception as e:
                    errors += 1
                    console.print(f"[yellow]Warning: Error saving game {game.id}: {e}[/yellow]")

        except Exception as e:
            console.print(f"[red]Error fetching games: {e}[/red]")
            raise typer.Exit(1)

    # Summary
    console.print()
    console.print(f"[green]Fetched:[/green] {fetched} games")
    if skipped > 0:
        console.print(f"[yellow]Skipped:[/yellow] {skipped} existing games")
    if errors > 0:
        console.print(f"[red]Errors:[/red] {errors}")

    total_games = repo.count(target_username)
    console.print(f"\n[dim]Total games in database for {target_username}: {total_games}[/dim]")


@app.command("game")
def fetch_single_game(
    game_id: str = typer.Argument(..., help="Lichess game ID to fetch"),
) -> None:
    """Fetch a single game by ID."""
    config = get_config()
    init_database()
    repo = GameRepository()

    if repo.exists(game_id):
        console.print(f"[yellow]Game {game_id} already exists in database[/yellow]")
        return

    client = LichessClient(token=config.lichess.token)

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        task = progress.add_task(f"Fetching game {game_id}...", total=None)

        try:
            game = client.fetch_game(game_id)
            if game:
                repo.save(game)
                progress.update(task, description=f"[green]Fetched game {game_id}[/green]")
            else:
                console.print(f"[red]Game {game_id} not found[/red]")
                raise typer.Exit(1)
        except Exception as e:
            console.print(f"[red]Error fetching game: {e}[/red]")
            raise typer.Exit(1)
