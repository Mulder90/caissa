"""Pattern detail screen showing examples of a specific pattern."""

from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import DataTable, Static

from caissa.core.models import Mistake, PatternCategory, Position
from caissa.persistence.repository import MistakeRepository, PositionRepository
from caissa.tui.screens.pattern_list import PATTERN_NAMES
from caissa.tui.screens.position_view import PositionModal
from caissa.tui.widgets.chess_board import ChessBoard


class PatternDetailScreen(Screen):
    """Screen showing examples of a specific pattern."""

    DEFAULT_CSS = """
    PatternDetailScreen {
        height: 100%;
        width: 100%;
        layout: vertical;
    }

    #detail-header {
        height: 3;
        width: 100%;
        padding: 0 1;
        background: $primary;
        color: $text;
        text-style: bold;
    }

    #detail-content {
        height: 1fr;
        width: 100%;
        layout: horizontal;
    }

    #examples-panel {
        width: 1fr;
        height: 100%;
    }

    #preview-panel {
        width: 2fr;
        height: 100%;
        padding: 1;
        border-left: solid $primary;
    }

    #preview-board {
        height: auto;
        width: auto;
    }

    #preview-info {
        padding: 1;
        margin-top: 1;
    }

    #examples-table {
        height: 100%;
        width: 100%;
    }

    DataTable > .datatable--cursor {
        background: $accent;
    }
    """

    BINDINGS = [
        Binding("escape", "go_back", "Back"),
        Binding("enter", "view_position", "View"),
        Binding("l", "open_lichess", "Lichess"),
    ]

    def __init__(
        self,
        pattern_type: PatternCategory,
        username: str,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.pattern_type = pattern_type
        self.username = username
        self.mistakes: list[Mistake] = []
        self.positions: dict[int, Position] = {}
        self.selected_mistake: Mistake | None = None

    def compose(self) -> ComposeResult:
        """Create the pattern detail layout."""
        pattern_name = PATTERN_NAMES.get(self.pattern_type, self.pattern_type.value)
        yield Static(f"Pattern: {pattern_name}", id="detail-header")

        with Horizontal(id="detail-content"):
            with Vertical(id="examples-panel"):
                yield DataTable(id="examples-table", cursor_type="row")
            with Vertical(id="preview-panel"):
                yield ChessBoard(id="preview-board")
                yield Static("Select an example to preview", id="preview-info")

    def on_mount(self) -> None:
        """Load pattern examples when mounted."""
        table = self.query_one("#examples-table", DataTable)
        table.add_columns("Game", "Move", "Played", "Best", "CP Loss", "Phase")
        self._load_examples()

    def _load_examples(self) -> None:
        """Load examples of this pattern from database."""
        mistake_repo = MistakeRepository()
        position_repo = PositionRepository()

        self.mistakes = mistake_repo.get_by_category(
            self.pattern_type, self.username, limit=50
        )

        # Load positions for each mistake
        for mistake in self.mistakes:
            pos = position_repo.get_by_id(mistake.position_id)
            if pos:
                self.positions[mistake.position_id] = pos

        # Populate table
        table = self.query_one("#examples-table", DataTable)
        table.clear()

        for mistake in self.mistakes:
            pos = self.positions.get(mistake.position_id)
            if not pos:
                continue

            move_num = (pos.ply + 1) // 2
            game_id = mistake.game_id[:8]  # Short game ID
            phase = pos.phase.value.capitalize() if pos.phase else "?"

            table.add_row(
                game_id,
                f"{move_num}.",
                pos.move_san or "?",
                pos.best_move_san or "?",
                f"{mistake.centipawn_loss:.0f}",
                phase,
                key=str(mistake.position_id),
            )

    def on_data_table_row_highlighted(self, event: DataTable.RowHighlighted) -> None:
        """Update preview when row is highlighted."""
        if event.row_key is None:
            return

        try:
            position_id = int(event.row_key.value)
            pos = self.positions.get(position_id)
            if pos:
                self._update_preview(pos)
                # Find the mistake for this position
                for m in self.mistakes:
                    if m.position_id == position_id:
                        self.selected_mistake = m
                        break
        except (ValueError, TypeError):
            pass

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Open position modal when row is selected."""
        self.action_view_position()

    def _update_preview(self, pos: Position) -> None:
        """Update the preview panel with position info."""
        board = self.query_one("#preview-board", ChessBoard)
        board.update_position(
            pos.fen,
            move_uci=pos.move_uci,
            best_move_uci=pos.best_move_uci,
        )

        info = self.query_one("#preview-info", Static)
        eval_before = f"{pos.eval_before / 100:+.1f}" if pos.eval_before else "?"
        eval_after = f"{pos.eval_after / 100:+.1f}" if pos.eval_after else "?"
        eval_drop = f"{pos.eval_drop:.0f}" if pos.eval_drop else "?"

        info.update(
            f"Played: [yellow]{pos.move_san}[/yellow]  "
            f"Best: [green]{pos.best_move_san}[/green]\n"
            f"Eval: {eval_before} \u2192 {eval_after} ({eval_drop} cp)"
        )

    def action_go_back(self) -> None:
        """Go back to pattern list."""
        self.app.pop_screen()

    def action_view_position(self) -> None:
        """Open the position modal for the selected example."""
        table = self.query_one("#examples-table", DataTable)
        if table.cursor_row is None:
            return

        row_key = table.get_row_at(table.cursor_row)
        if not row_key:
            return

        # Get the position ID from the row key
        try:
            # The key is stored when adding the row
            keys = list(self.positions.keys())
            if 0 <= table.cursor_row < len(keys):
                position_id = keys[table.cursor_row]
                pos = self.positions.get(position_id)
                if pos and self.selected_mistake:
                    self.app.push_screen(
                        PositionModal(pos, self.selected_mistake)
                    )
        except (ValueError, IndexError):
            pass

    def action_open_lichess(self) -> None:
        """Open the current game in Lichess."""
        if self.selected_mistake:
            url = f"https://lichess.org/{self.selected_mistake.game_id}"
            self.app.notify(f"Lichess: {url}", title="Game Link")
