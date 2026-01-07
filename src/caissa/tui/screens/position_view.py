"""Position view modal for detailed position analysis."""

import subprocess
import sys

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Static

from caissa.core.models import Mistake, MoveQuality, Position
from caissa.tui.screens.pattern_list import PATTERN_NAMES
from caissa.tui.widgets.chess_board import ChessBoard
from caissa.tui.widgets.eval_bar import EvalBar

QUALITY_LABELS = {
    MoveQuality.BEST: ("Best", "green"),
    MoveQuality.GOOD: ("Good", "dim"),
    MoveQuality.INACCURACY: ("Inaccuracy", "yellow"),
    MoveQuality.MISTAKE: ("Mistake", "red"),
    MoveQuality.BLUNDER: ("Blunder", "red bold"),
}


class PositionModal(ModalScreen):
    """Modal screen showing detailed position analysis."""

    DEFAULT_CSS = """
    PositionModal {
        align: center middle;
    }

    #modal-container {
        width: 75;
        height: 30;
        background: $surface;
        border: thick $primary;
        padding: 1;
    }

    #modal-header {
        height: 3;
        padding: 0 1;
        background: $primary;
        color: $text;
        text-style: bold;
        text-align: center;
    }

    #modal-content {
        height: 1fr;
        layout: horizontal;
    }

    #board-panel {
        width: auto;
        height: auto;
        padding: 0 1;
    }

    #info-panel {
        width: 1fr;
        height: 100%;
        padding: 0 1;
        border-left: solid $primary;
    }

    #move-info {
        height: auto;
        padding: 0;
    }

    #pattern-info {
        height: auto;
        padding: 1;
        margin-top: 1;
        background: $surface-darken-1;
    }

    #time-info {
        height: auto;
        padding: 0;
        margin-top: 1;
    }

    #eval-bar {
        height: 1;
        margin-top: 1;
    }

    #modal-footer {
        height: 3;
        align: center middle;
    }

    Button {
        margin: 0 1;
    }
    """

    BINDINGS = [
        Binding("escape", "close", "Close"),
        Binding("l", "open_lichess", "Lichess"),
    ]

    def __init__(self, position: Position, mistake: Mistake, **kwargs) -> None:
        super().__init__(**kwargs)
        self.position = position
        self.mistake = mistake

    def compose(self) -> ComposeResult:
        """Create the modal layout."""
        move_num = (self.position.ply + 1) // 2
        quality_label, _ = QUALITY_LABELS.get(
            self.position.move_quality, ("Unknown", "dim")
        )

        with Container(id="modal-container"):
            yield Static(
                f"Move {move_num}: {self.position.move_san} ({quality_label})",
                id="modal-header",
            )

            with Horizontal(id="modal-content"):
                with Vertical(id="board-panel"):
                    move_uci = self.position.move_uci
                    best_uci = self.position.best_move_uci
                    yield ChessBoard(
                        fen=self.position.fen,
                        highlight_from=move_uci[:2] if move_uci else None,
                        highlight_to=move_uci[2:4] if move_uci else None,
                        highlight_best_from=best_uci[:2] if best_uci else None,
                        highlight_best_to=best_uci[2:4] if best_uci else None,
                    )

                with Vertical(id="info-panel"):
                    yield Static(self._build_move_info(), id="move-info")
                    yield EvalBar(
                        eval_before=self.position.eval_before,
                        eval_after=self.position.eval_after,
                        id="eval-bar",
                    )
                    yield Static(self._build_pattern_info(), id="pattern-info")
                    yield Static(self._build_time_info(), id="time-info")

            with Horizontal(id="modal-footer"):
                yield Button("Close [Esc]", id="close-btn", variant="primary")
                yield Button("Lichess [L]", id="lichess-btn")

    def _build_move_info(self) -> str:
        """Build the move information text."""
        played = self.position.move_san or "?"
        best = self.position.best_move_san or "?"

        eval_before = (
            f"{self.position.eval_before / 100:+.2f}"
            if self.position.eval_before is not None
            else "?"
        )
        eval_after = (
            f"{self.position.eval_after / 100:+.2f}"
            if self.position.eval_after is not None
            else "?"
        )
        eval_drop = (
            f"{self.position.eval_drop:.0f}"
            if self.position.eval_drop is not None
            else "?"
        )

        return (
            f"[yellow]Played:[/yellow] {played}\n"
            f"[green]Best:[/green]   {best}\n\n"
            f"[dim]Eval:[/dim] {eval_before} \u2192 {eval_after}\n"
            f"[red]Loss:[/red] {eval_drop} centipawns"
        )

    def _build_pattern_info(self) -> str:
        """Build the pattern information text."""
        pattern_name = PATTERN_NAMES.get(
            self.mistake.category, self.mistake.category.value
        )
        severity = self.mistake.severity.value.capitalize() if self.mistake.severity else "?"
        phase = self.position.phase.value.capitalize() if self.position.phase else "?"

        info = f"[bold]Pattern:[/bold] {pattern_name}\n"
        info += f"[bold]Severity:[/bold] {severity}\n"
        info += f"[bold]Phase:[/bold] {phase}\n"

        # Add tactical motif details if present
        context = self.mistake.context or {}
        tactic = context.get("tactic")
        if tactic:
            info += f"\n[bold]Tactic:[/bold] {tactic.get('type', '?')}\n"
            targets = tactic.get("target_pieces", [])
            if targets:
                info += f"[dim]Targets:[/dim] {', '.join(targets)}"

        return info

    def _build_time_info(self) -> str:
        """Build the time information text."""
        clock = self.position.clock_seconds
        time_spent = self.position.time_spent

        if clock is None and time_spent is None:
            return "[dim]No clock data[/dim]"

        info = ""
        if clock is not None:
            minutes, seconds = divmod(clock, 60)
            info += f"[bold]Clock:[/bold] {minutes}:{seconds:02d}\n"

        if time_spent is not None:
            if time_spent >= 60:
                minutes, seconds = divmod(time_spent, 60)
                info += f"[bold]Time spent:[/bold] {minutes}m {seconds}s"
            else:
                info += f"[bold]Time spent:[/bold] {time_spent}s"

        if self.mistake.is_time_trouble:
            info += "\n[red bold]IN TIME TROUBLE[/red bold]"

        return info

    def on_button_pressed(self, event: Button.Pressed) -> None:
        """Handle button presses."""
        if event.button.id == "close-btn":
            self.action_close()
        elif event.button.id == "lichess-btn":
            self.action_open_lichess()

    def action_close(self) -> None:
        """Close the modal."""
        self.app.pop_screen()

    def action_open_lichess(self) -> None:
        """Open the game in Lichess browser."""
        game_id = self.mistake.game_id
        ply = self.position.ply
        url = f"https://lichess.org/{game_id}#{ply}"

        # Try to open in browser
        try:
            if sys.platform == "darwin":
                subprocess.run(["open", url], check=False)
            elif sys.platform == "linux":
                subprocess.run(["xdg-open", url], check=False)
            else:
                # Windows
                subprocess.run(["start", url], shell=True, check=False)
            self.app.notify(f"Opening: {url}")
        except Exception:
            self.app.notify(f"URL: {url}", title="Copy this link")
