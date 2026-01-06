"""Analyze CLI commands for Caissa."""

import typer
from rich.console import Console
from rich.progress import BarColumn, Progress, SpinnerColumn, TaskProgressColumn, TextColumn
from rich.table import Table

from caissa.analysis.evaluator import PositionEvaluator
from caissa.core.config import get_config
from caissa.core.models import MoveQuality
from caissa.persistence.database import init_database
from caissa.persistence.repository import GameRepository, PositionRepository

app = typer.Typer()
console = Console()


@app.callback(invoke_without_command=True)
def analyze(
    ctx: typer.Context,
    depth: int = typer.Option(
        None,
        "--depth",
        "-d",
        help="Stockfish analysis depth (default: from config)",
    ),
    force: bool = typer.Option(
        False,
        "--force",
        "-f",
        help="Re-analyze already analyzed games",
    ),
    max_games: int | None = typer.Option(
        None,
        "--max",
        "-m",
        help="Maximum games to analyze",
    ),
    username: str | None = typer.Option(
        None,
        "--username",
        "-u",
        help="Analyze games for specific username",
    ),
) -> None:
    """Analyze fetched games with Stockfish."""
    if ctx.invoked_subcommand is not None:
        return

    config = get_config()
    init_database()

    # Check for Stockfish
    sf_path = config.stockfish.find_stockfish()
    if sf_path is None:
        console.print("[red]Error: Stockfish not found.[/red]")
        console.print("Install Stockfish and run 'caissa init' or set the path with:")
        console.print("  [cyan]caissa config set stockfish.path /path/to/stockfish[/cyan]")
        raise typer.Exit(1)

    game_repo = GameRepository()
    pos_repo = PositionRepository()

    # Get games to analyze
    target_username = username or config.lichess.username
    games = game_repo.get_all(
        username=target_username,
        unanalyzed_only=not force,
        limit=max_games,
    )

    if not games:
        if force:
            console.print("[yellow]No games found to analyze.[/yellow]")
        else:
            console.print("[green]All games already analyzed.[/green]")
            console.print("Use --force to re-analyze.")
        return

    analysis_depth_display = depth or config.stockfish.depth
    console.print(
        f"[cyan]Analyzing {len(games)} games with Stockfish "
        f"(depth={analysis_depth_display})...[/cyan]"
    )
    console.print()

    analysis_depth = depth or config.stockfish.depth
    total_positions = 0
    total_blunders = 0
    total_mistakes = 0
    total_inaccuracies = 0

    try:
        with PositionEvaluator() as evaluator:
            for game_idx, game in enumerate(games):
                opening = game.opening_name or "Unknown opening"
                console.print(f"[dim]Game {game_idx + 1}/{len(games)}: {game.id} ({opening})[/dim]")

                with Progress(
                    SpinnerColumn(),
                    TextColumn("[progress.description]{task.description}"),
                    BarColumn(),
                    TaskProgressColumn(),
                    console=console,
                    transient=True,
                ) as progress:
                    task = progress.add_task("Analyzing...", total=100)

                    def update_progress(current: int, total: int) -> None:
                        pct = int(current / total * 100) if total > 0 else 0
                        progress.update(task, completed=pct)

                    # Clear existing positions if re-analyzing
                    if force:
                        pos_repo.delete_by_game(game.id)

                    # Analyze the game
                    positions = evaluator.evaluate_game(
                        game,
                        depth=analysis_depth,
                        progress_callback=update_progress,
                    )

                    # Save positions
                    if positions:
                        pos_repo.save_batch(positions)

                    # Mark game as analyzed
                    game_repo.mark_analyzed(game.id)

                # Count results
                player_positions = [p for p in positions if p.is_player_move]
                total_positions += len(player_positions)

                blunders = sum(1 for p in player_positions if p.move_quality == MoveQuality.BLUNDER)
                mistakes = sum(1 for p in player_positions if p.move_quality == MoveQuality.MISTAKE)
                inaccuracies = sum(
                    1 for p in player_positions if p.move_quality == MoveQuality.INACCURACY
                )

                total_blunders += blunders
                total_mistakes += mistakes
                total_inaccuracies += inaccuracies

                # Show per-game summary
                if blunders or mistakes or inaccuracies:
                    console.print(
                        f"  [red]Blunders: {blunders}[/red] | "
                        f"[yellow]Mistakes: {mistakes}[/yellow] | "
                        f"[blue]Inaccuracies: {inaccuracies}[/blue]"
                    )
                else:
                    console.print("  [green]No significant errors[/green]")

    except FileNotFoundError as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)
    except Exception as e:
        console.print(f"[red]Analysis error: {e}[/red]")
        raise typer.Exit(1)

    # Summary
    console.print()
    console.print("[bold]Analysis Complete[/bold]")
    console.print(f"Games analyzed: {len(games)}")
    console.print(f"Positions analyzed: {total_positions}")
    console.print()

    table = Table(title="Summary")
    table.add_column("Type", style="cyan")
    table.add_column("Count", style="magenta")
    table.add_column("Per Game", style="yellow")

    avg_blunders = total_blunders / len(games) if games else 0
    avg_mistakes = total_mistakes / len(games) if games else 0
    avg_inaccuracies = total_inaccuracies / len(games) if games else 0

    table.add_row("Blunders", str(total_blunders), f"{avg_blunders:.1f}")
    table.add_row("Mistakes", str(total_mistakes), f"{avg_mistakes:.1f}")
    table.add_row("Inaccuracies", str(total_inaccuracies), f"{avg_inaccuracies:.1f}")

    console.print(table)


@app.command("game")
def analyze_game(
    game_id: str = typer.Argument(..., help="Game ID to analyze"),
    depth: int = typer.Option(None, "--depth", "-d", help="Stockfish depth"),
) -> None:
    """Analyze a single game."""
    config = get_config()
    init_database()

    sf_path = config.stockfish.find_stockfish()
    if sf_path is None:
        console.print("[red]Error: Stockfish not found.[/red]")
        raise typer.Exit(1)

    game_repo = GameRepository()
    pos_repo = PositionRepository()

    game = game_repo.get_by_id(game_id)
    if game is None:
        console.print(f"[red]Game {game_id} not found in database.[/red]")
        raise typer.Exit(1)

    console.print(f"[cyan]Analyzing game {game_id}...[/cyan]")
    console.print(f"Opening: {game.opening_name}")
    console.print(f"Result: {game.player_result.value} ({game.result})")
    console.print()

    analysis_depth = depth or config.stockfish.depth

    try:
        with PositionEvaluator() as evaluator:
            with Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                TaskProgressColumn(),
                console=console,
            ) as progress:
                task = progress.add_task("Analyzing positions...", total=100)

                def update_progress(current: int, total: int) -> None:
                    pct = int(current / total * 100) if total > 0 else 0
                    progress.update(task, completed=pct)

                # Clear existing and re-analyze
                pos_repo.delete_by_game(game.id)

                positions = evaluator.evaluate_game(
                    game,
                    depth=analysis_depth,
                    progress_callback=update_progress,
                )

                pos_repo.save_batch(positions)
                game_repo.mark_analyzed(game.id)

    except Exception as e:
        console.print(f"[red]Error: {e}[/red]")
        raise typer.Exit(1)

    # Show results
    console.print()
    console.print("[bold]Analysis Results[/bold]")
    console.print()

    player_positions = [p for p in positions if p.is_player_move and p.move_quality]

    # Summary
    quality_counts = {}
    for p in player_positions:
        q = p.move_quality.value if p.move_quality else "unknown"
        quality_counts[q] = quality_counts.get(q, 0) + 1

    table = Table(title=f"Move Quality ({len(player_positions)} moves)")
    table.add_column("Quality", style="cyan")
    table.add_column("Count", style="magenta")

    for quality in ["best", "good", "inaccuracy", "mistake", "blunder"]:
        count = quality_counts.get(quality, 0)
        style = {
            "best": "green",
            "good": "green",
            "inaccuracy": "blue",
            "mistake": "yellow",
            "blunder": "red",
        }.get(quality, "white")
        table.add_row(f"[{style}]{quality.title()}[/{style}]", str(count))

    console.print(table)

    # Show mistakes
    mistakes = [
        p for p in player_positions if p.move_quality in [MoveQuality.MISTAKE, MoveQuality.BLUNDER]
    ]

    if mistakes:
        console.print()
        console.print("[bold]Key Mistakes[/bold]")

        for p in mistakes[:5]:  # Show top 5
            quality_color = "red" if p.move_quality == MoveQuality.BLUNDER else "yellow"
            quality_val = p.move_quality.value
            console.print(
                f"\n  Move {p.ply}: [{quality_color}]{p.move_san}[/{quality_color}] ({quality_val})"
            )
            console.print(f"    Best: [green]{p.best_move_san}[/green]")
            console.print(f"    Eval drop: {p.eval_drop:.0f} cp")
            console.print(f"    Phase: {p.phase.value}")
            if p.clock_seconds:
                console.print(f"    Clock: {p.clock_seconds}s")
