"""Game detail screen showing moves and analysis."""

import subprocess
import sys

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Static

from caissa.core.models import Game, Mistake, MoveQuality, Position
from caissa.persistence.repository import MistakeRepository, PositionRepository
from caissa.tui.screens.pattern_list import PATTERN_NAMES
from caissa.tui.screens.position_view import PositionModal
from caissa.tui.widgets.chess_board import ChessBoard
from caissa.tui.widgets.eval_bar import EvalBar
from caissa.tui.widgets.move_list import MoveList


class GameDetailScreen(Screen):
    """Screen showing detailed game analysis with move navigation."""

    DEFAULT_CSS = """
    GameDetailScreen {
        height: 100%;
        width: 100%;
        layout: vertical;
    }

    #game-header {
        height: 3;
        width: 100%;
        padding: 0 1;
        background: $primary;
        color: $text;
    }

    #game-content {
        height: 1fr;
        width: 100%;
        layout: horizontal;
    }

    #moves-panel {
        width: 25;
        height: 100%;
        border-right: solid $primary;
    }

    #board-panel {
        width: 1fr;
        height: 100%;
        align: center middle;
        padding: 1;
    }

    #game-board {
        width: auto;
        height: auto;
    }

    #eval-bar-container {
        height: 3;
        width: 100%;
        padding: 0 1;
    }

    #analysis-panel {
        width: 35;
        height: 100%;
        padding: 1;
        border-left: solid $primary;
    }

    #position-info {
        height: auto;
        padding: 0;
    }

    #mistake-info {
        height: auto;
        padding: 1;
        margin-top: 1;
        background: $surface-darken-1;
    }

    MoveList {
        height: 100%;
    }
    """

    BINDINGS = [
        Binding("escape", "go_back", "Back"),
        Binding("enter", "view_position", "View Detail"),
        Binding("l", "open_lichess", "Lichess"),
        Binding("up", "move_up", "Prev Move", show=False),
        Binding("down", "move_down", "Next Move", show=False),
    ]

    def __init__(self, game: Game, **kwargs) -> None:
        super().__init__(**kwargs)
        self.game = game
        self.positions: list[Position] = []
        self.mistakes: dict[int, Mistake] = {}  # position_id -> mistake
        self.current_position: Position | None = None

    def compose(self) -> ComposeResult:
        """Create the game detail layout."""
        # Header with game info
        result_str = self.game.player_result.value.capitalize()
        header_text = (
            f"[bold]{self.game.player_username}[/bold] vs "
            f"[bold]{self.game.opponent_username}[/bold]  "
            f"({result_str})  |  {self.game.time_control}  |  "
            f"{self.game.opening_name or self.game.opening_eco or '?'}"
        )
        yield Static(header_text, id="game-header")

        with Horizontal(id="game-content"):
            with Vertical(id="moves-panel"):
                yield MoveList(id="move-list")

            with Vertical(id="board-panel"):
                yield ChessBoard(id="game-board")
                with Vertical(id="eval-bar-container"):
                    yield EvalBar(id="game-eval-bar")

            with Vertical(id="analysis-panel"):
                yield Static("Select a move", id="position-info")
                yield Static("", id="mistake-info")

    def on_mount(self) -> None:
        """Load game data when mounted."""
        self._load_game_data()

    def _load_game_data(self) -> None:
        """Load positions and mistakes for this game."""
        position_repo = PositionRepository()
        mistake_repo = MistakeRepository()

        self.positions = position_repo.get_by_game(self.game.id)
        mistakes = mistake_repo.get_by_game(self.game.id)

        # Index mistakes by position_id
        self.mistakes = {m.position_id: m for m in mistakes}

        # Update move list
        move_list = self.query_one("#move-list", MoveList)
        move_list.update_moves(self.positions, self.game.player_color)

        # Select first position
        if self.positions:
            self._update_position(self.positions[0])

    def on_option_list_option_highlighted(self, event) -> None:
        """Handle move selection in the list."""
        move_list = self.query_one("#move-list", MoveList)
        pos = move_list.get_selected_position()
        if pos:
            self._update_position(pos)

    def _update_position(self, pos: Position) -> None:
        """Update all panels for the selected position."""
        self.current_position = pos

        # Update board
        board = self.query_one("#game-board", ChessBoard)
        board.update_position(
            pos.fen,
            move_uci=pos.move_uci,
            best_move_uci=pos.best_move_uci if pos.is_player_move else None,
        )

        # Update eval bar
        eval_bar = self.query_one("#game-eval-bar", EvalBar)
        eval_bar.update_eval(pos.eval_before, pos.eval_after)

        # Update position info
        self._update_position_info(pos)

        # Update mistake info
        self._update_mistake_info(pos)

    def _update_position_info(self, pos: Position) -> None:
        """Update the position information panel."""
        info = self.query_one("#position-info", Static)

        move_num = (pos.ply + 1) // 2
        is_white = pos.ply % 2 == 1
        side = "White" if is_white else "Black"

        # Quality indicator
        quality_map = {
            MoveQuality.BEST: "[green]Best[/green]",
            MoveQuality.GOOD: "[dim]Good[/dim]",
            MoveQuality.INACCURACY: "[yellow]Inaccuracy[/yellow]",
            MoveQuality.MISTAKE: "[red]Mistake[/red]",
            MoveQuality.BLUNDER: "[red bold]Blunder[/red bold]",
        }
        quality = quality_map.get(pos.move_quality, "?")

        # Build info text
        text = f"[bold]Move {move_num}[/bold] ({side})\n\n"
        text += f"Played: [yellow]{pos.move_san or '?'}[/yellow]\n"

        if pos.is_player_move and pos.best_move_san:
            text += f"Best:   [green]{pos.best_move_san}[/green]\n"

        text += f"\nQuality: {quality}\n"

        if pos.eval_before is not None and pos.eval_after is not None:
            eval_before = pos.eval_before / 100
            eval_after = pos.eval_after / 100
            text += f"\nEval: {eval_before:+.2f} \u2192 {eval_after:+.2f}"
            if pos.eval_drop:
                text += f"\n[red]Loss: {pos.eval_drop:.0f} cp[/red]"

        info.update(text)

    def _update_mistake_info(self, pos: Position) -> None:
        """Update the mistake information panel."""
        info = self.query_one("#mistake-info", Static)

        if pos.id is None:
            info.update("")
            return

        mistake = self.mistakes.get(pos.id)
        if not mistake:
            if pos.is_player_move:
                info.update("[dim]No pattern detected[/dim]")
            else:
                info.update("[dim]Opponent's move[/dim]")
            return

        pattern_name = PATTERN_NAMES.get(mistake.category, mistake.category.value)

        text = "[bold red]Pattern Detected[/bold red]\n\n"
        text += f"[bold]{pattern_name}[/bold]\n"
        text += f"CP Loss: {mistake.centipawn_loss:.0f}\n"

        if mistake.is_time_trouble:
            text += "\n[red]Time trouble![/red]\n"

        # Show tactic details
        context = mistake.context or {}
        tactic = context.get("tactic")
        if tactic:
            tactic_type = tactic.get("type", "").replace("_", " ").title()
            text += f"\nTactic: {tactic_type}\n"
            targets = tactic.get("target_pieces", [])
            if targets:
                text += f"Targets: {', '.join(targets)}\n"

        info.update(text)

    def action_go_back(self) -> None:
        """Go back to game list."""
        self.app.pop_screen()

    def action_view_position(self) -> None:
        """Open position modal for current move."""
        if not self.current_position:
            return

        mistake = self.mistakes.get(self.current_position.id) if self.current_position.id else None

        if mistake:
            self.app.push_screen(PositionModal(self.current_position, mistake))
        else:
            self.app.notify("No mistake detected for this move")

    def action_open_lichess(self) -> None:
        """Open the game in Lichess browser."""
        ply = self.current_position.ply if self.current_position else 0
        url = f"https://lichess.org/{self.game.id}#{ply}"

        try:
            if sys.platform == "darwin":
                subprocess.run(["open", url], check=False)
            elif sys.platform == "linux":
                subprocess.run(["xdg-open", url], check=False)
            else:
                subprocess.run(["start", url], shell=True, check=False)
            self.app.notify(f"Opening: {url}")
        except Exception:
            self.app.notify(f"URL: {url}", title="Copy this link")

    def action_move_up(self) -> None:
        """Move to previous position."""
        move_list = self.query_one("#move-list", MoveList)
        if move_list.highlighted is not None and move_list.highlighted > 0:
            move_list.highlighted -= 1

    def action_move_down(self) -> None:
        """Move to next position."""
        move_list = self.query_one("#move-list", MoveList)
        if move_list.highlighted is not None:
            move_list.highlighted += 1
