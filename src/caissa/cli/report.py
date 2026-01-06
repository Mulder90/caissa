"""Report CLI commands for Caissa."""

import json

import typer
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from caissa.core.config import get_config
from caissa.core.models import MoveQuality
from caissa.persistence.database import init_database
from caissa.persistence.repository import (
    GameRepository,
    MistakeRepository,
    PatternRepository,
    PositionRepository,
)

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
    output_format: str = typer.Option(
        "rich",
        "--format",
        "-f",
        help="Output format: rich, json",
    ),
) -> None:
    """Show weakness pattern summary."""
    config = get_config()
    init_database()

    target_username = username or config.lichess.username
    if not target_username:
        console.print("[red]Error: No username specified.[/red]")
        raise typer.Exit(1)

    pattern_repo = PatternRepository()
    patterns = pattern_repo.get_top_patterns(target_username, limit=top)

    if not patterns:
        console.print(f"[yellow]No patterns found for {target_username}.[/yellow]")
        console.print("Run 'caissa analyze' first to analyze games.")
        return

    if output_format == "json":
        data = [
            {
                "pattern": p.pattern_type.value,
                "count": p.occurrence_count,
                "avg_cp_loss": p.avg_centipawn_loss,
                "total_cp_loss": p.total_centipawn_loss,
                "examples": p.example_position_ids,
            }
            for p in patterns
        ]
        console.print(json.dumps(data, indent=2))
        return

    # Rich table output
    console.print(f"\n[bold]Weakness Patterns for {target_username}[/bold]\n")

    table = Table(title=f"Top {len(patterns)} Patterns")
    table.add_column("#", style="dim")
    table.add_column("Pattern", style="cyan")
    table.add_column("Count", style="magenta", justify="right")
    table.add_column("Avg CP Loss", style="yellow", justify="right")
    table.add_column("Total CP Loss", style="red", justify="right")
    table.add_column("Impact", style="green", justify="right")

    for i, p in enumerate(patterns, 1):
        pattern_name = p.pattern_type.value.replace("_", " ").title()
        impact = p.occurrence_count * p.avg_centipawn_loss
        table.add_row(
            str(i),
            pattern_name,
            str(p.occurrence_count),
            f"{p.avg_centipawn_loss:.0f}",
            f"{p.total_centipawn_loss:.0f}",
            f"{impact:.0f}",
        )

    console.print(table)
    console.print("\n[dim]Impact = Count × Avg CP Loss (higher = more important to fix)[/dim]")


@app.command("game")
def game_report(
    game_id: str = typer.Argument(..., help="Game ID to report on"),
    output_format: str = typer.Option("rich", "--format", "-f", help="Output format: rich, json"),
    show_all: bool = typer.Option(False, "--all", "-a", help="Show all moves, not just mistakes"),
) -> None:
    """Show detailed report for a single game."""
    init_database()

    game_repo = GameRepository()
    pos_repo = PositionRepository()
    mistake_repo = MistakeRepository()

    game = game_repo.get_by_id(game_id)
    if game is None:
        console.print(f"[red]Game {game_id} not found.[/red]")
        raise typer.Exit(1)

    positions = pos_repo.get_by_game(game_id)
    mistakes = mistake_repo.get_by_game(game_id)

    if not positions:
        console.print(f"[yellow]Game {game_id} has not been analyzed yet.[/yellow]")
        console.print("Run 'caissa analyze game {game_id}' first.")
        raise typer.Exit(1)

    # Create mistake lookup
    mistake_by_pos = {m.position_id: m for m in mistakes}

    if output_format == "json":
        _output_game_json(game, positions, mistakes)
        return

    # Rich output
    _output_game_rich(game, positions, mistake_by_pos, show_all)


def _output_game_json(game, positions, mistakes) -> None:
    """Output game report as JSON."""
    data = {
        "game": {
            "id": game.id,
            "url": game.lichess_url,
            "player": game.player_username,
            "color": game.player_color,
            "opponent": game.opponent_username,
            "player_rating": game.player_rating,
            "opponent_rating": game.opponent_rating,
            "result": game.result,
            "player_result": game.player_result.value,
            "time_control": game.time_control,
            "opening": game.opening_name,
            "played_at": game.played_at.isoformat() if game.played_at else None,
        },
        "summary": {
            "total_moves": len([p for p in positions if p.is_player_move]),
            "blunders": len([p for p in positions if p.move_quality == MoveQuality.BLUNDER]),
            "mistakes": len([p for p in positions if p.move_quality == MoveQuality.MISTAKE]),
            "inaccuracies": len([p for p in positions if p.move_quality == MoveQuality.INACCURACY]),
        },
        "mistakes": [
            {
                "ply": m.context.get("ply"),
                "move_number": m.context.get("move_number"),
                "played": m.context.get("played_move"),
                "best": m.context.get("best_move"),
                "fen": m.context.get("fen"),
                "phase": m.context.get("phase"),
                "eval_drop": m.centipawn_loss,
                "pattern": m.category.value,
                "subcategory": m.subcategory,
                "severity": m.severity.value,
                "is_time_trouble": m.is_time_trouble,
                "clock": m.context.get("clock_seconds"),
                "time_spent": m.context.get("time_spent"),
                "tactic": m.context.get("tactic"),
            }
            for m in mistakes
        ],
    }
    console.print(json.dumps(data, indent=2))


def _output_game_rich(game, positions, mistake_by_pos, show_all) -> None:
    """Output game report with rich formatting."""
    # Game info panel
    info_text = (
        f"[bold]ID:[/bold] {game.id}\n"
        f"[bold]URL:[/bold] {game.lichess_url}\n"
        f"[bold]Player:[/bold] {game.player_username} ({game.player_color})\n"
        f"[bold]Opponent:[/bold] {game.opponent_username}\n"
        f"[bold]Rating:[/bold] {game.player_rating} vs {game.opponent_rating}\n"
        f"[bold]Result:[/bold] {game.player_result.value} ({game.result})\n"
        f"[bold]Time Control:[/bold] {game.time_control}\n"
        f"[bold]Opening:[/bold] {game.opening_name or 'Unknown'}"
    )
    console.print(Panel(info_text, title="Game Info"))

    # Summary stats
    player_positions = [p for p in positions if p.is_player_move and p.move_quality]

    quality_counts = {
        "best": 0,
        "good": 0,
        "inaccuracy": 0,
        "mistake": 0,
        "blunder": 0,
    }
    for p in player_positions:
        if p.move_quality:
            quality_counts[p.move_quality.value] = quality_counts.get(p.move_quality.value, 0) + 1

    summary_table = Table(title="Move Quality Summary")
    summary_table.add_column("Quality", style="cyan")
    summary_table.add_column("Count", justify="right")
    summary_table.add_column("Percentage", justify="right")

    total = len(player_positions)
    for quality, count in quality_counts.items():
        pct = (count / total * 100) if total > 0 else 0
        style = {
            "best": "green",
            "good": "green",
            "inaccuracy": "blue",
            "mistake": "yellow",
            "blunder": "red",
        }.get(quality, "white")
        summary_table.add_row(f"[{style}]{quality.title()}[/{style}]", str(count), f"{pct:.1f}%")

    console.print(summary_table)

    # Pattern breakdown
    if mistake_by_pos:
        pattern_counts: dict[str, int] = {}
        for m in mistake_by_pos.values():
            pattern_name = m.category.value.replace("_", " ").title()
            pattern_counts[pattern_name] = pattern_counts.get(pattern_name, 0) + 1

        pattern_table = Table(title="Detected Patterns")
        pattern_table.add_column("Pattern", style="magenta")
        pattern_table.add_column("Count", justify="right")

        for pattern, count in sorted(pattern_counts.items(), key=lambda x: -x[1]):
            pattern_table.add_row(pattern, str(count))

        console.print(pattern_table)

    # Detailed mistake list
    console.print("\n[bold]Mistake Details[/bold]\n")

    for p in positions:
        if not p.is_player_move:
            continue

        is_bad = p.move_quality in (
            MoveQuality.INACCURACY,
            MoveQuality.MISTAKE,
            MoveQuality.BLUNDER,
        )

        if not show_all and not is_bad:
            continue

        move_num = (p.ply + 1) // 2
        color_indicator = "." if game.player_color == "white" else "..."

        # Style based on quality
        if p.move_quality == MoveQuality.BLUNDER:
            style = "red bold"
            symbol = "??"
        elif p.move_quality == MoveQuality.MISTAKE:
            style = "yellow"
            symbol = "?"
        elif p.move_quality == MoveQuality.INACCURACY:
            style = "blue"
            symbol = "?!"
        elif p.move_quality == MoveQuality.BEST:
            style = "green"
            symbol = "!"
        else:
            style = "dim"
            symbol = ""

        move_str = f"{move_num}{color_indicator} [{style}]{p.move_san}[/{style}]"
        if symbol:
            move_str += f" {symbol}"

        console.print(move_str)

        # Show details for bad moves
        if is_bad:
            console.print(f"    Best move: [green]{p.best_move_san}[/green]")
            if p.eval_drop:
                console.print(f"    Eval drop: {p.eval_drop:.0f} cp")
            console.print(f"    Phase: {p.phase.value}")

            # Show pattern info
            if p.id and p.id in mistake_by_pos:
                m = mistake_by_pos[p.id]
                pattern_name = m.category.value.replace("_", " ").title()
                console.print(f"    Pattern: [magenta]{pattern_name}[/magenta]")

                if m.subcategory:
                    console.print(f"    Tactic: {m.subcategory}")

                if m.is_time_trouble:
                    clock = m.context.get("clock_formatted", "?")
                    console.print(f"    [yellow]⚠ Time trouble ({clock} remaining)[/yellow]")

                # Show tactic details if available
                tactic = m.context.get("tactic")
                if tactic and tactic.get("target_pieces"):
                    targets = ", ".join(tactic["target_pieces"])
                    console.print(f"    Targets: {targets}")

            if p.clock_seconds is not None:
                mins, secs = divmod(p.clock_seconds, 60)
                console.print(f"    Clock: {mins}:{secs:02d}")

            console.print(f"    FEN: [dim]{p.fen}[/dim]")
            console.print()


@app.command("prompt")
def generate_prompt(
    pattern: str = typer.Argument(..., help="Pattern type to generate prompt for"),
    username: str | None = typer.Option(None, "--username", "-u", help="Username"),
    output: str | None = typer.Option(
        None,
        "--output",
        "-o",
        help="Write to file instead of stdout",
    ),
) -> None:
    """Generate LLM prompt for a pattern."""
    console.print(f"[yellow]Prompt generation for '{pattern}' not yet implemented.[/yellow]")
    console.print("\nComing soon!")
