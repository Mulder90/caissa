"""Main Caissa TUI application."""

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.widgets import DataTable, Footer, Header, Static, TabbedContent, TabPane

from caissa.core.config import get_config
from caissa.core.models import GameResult, PatternCategory
from caissa.persistence.repository import (
    GameRepository,
    MistakeRepository,
    PatternRepository,
)

# Human-readable pattern names
PATTERN_NAMES = {
    PatternCategory.MISSED_FORK: "Missed Fork",
    PatternCategory.MISSED_PIN: "Missed Pin",
    PatternCategory.MISSED_SKEWER: "Missed Skewer",
    PatternCategory.MISSED_MATE: "Missed Mate",
    PatternCategory.MISSED_HANGING_PIECE: "Missed Hanging Piece",
    PatternCategory.MISSED_TACTIC: "Missed Tactic",
    PatternCategory.LEFT_PIECE_HANGING: "Left Piece Hanging",
    PatternCategory.TIME_TROUBLE_BLUNDER: "Time Trouble Blunder",
    PatternCategory.PREMATURE_MOVE: "Premature Move",
    PatternCategory.OPENING_ERROR: "Opening Error",
    PatternCategory.MIDDLEGAME_ERROR: "Middlegame Error",
    PatternCategory.ENDGAME_ERROR: "Endgame Error",
}


class CaissaApp(App):
    """Interactive TUI for browsing games and patterns."""

    TITLE = "Caissa"
    SUB_TITLE = "Chess Weakness Analyzer"

    CSS = """
    Screen {
        background: $surface;
    }

    .section-header {
        height: 3;
        width: 100%;
        padding: 1;
        background: $primary;
        color: $text;
        text-style: bold;
    }

    #pattern-table, #game-table {
        height: 1fr;
        width: 100%;
    }

    DataTable > .datatable--cursor {
        background: $accent;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("p", "show_patterns", "Patterns", show=True),
        Binding("g", "show_games", "Games", show=True),
        Binding("r", "refresh", "Refresh"),
        Binding("?", "show_help", "Help"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self.config = get_config()
        self.username = self.config.lichess.username
        self.games = []
        self.patterns = []

    def compose(self) -> ComposeResult:
        """Create the app layout."""
        yield Header()
        with TabbedContent(initial="patterns-tab"):
            with TabPane("Patterns", id="patterns-tab"):
                yield Static(
                    f"Weakness Patterns for {self.username}",
                    classes="section-header",
                )
                yield DataTable(id="pattern-table", cursor_type="row")
            with TabPane("Games", id="games-tab"):
                yield Static(
                    f"Games for {self.username}",
                    classes="section-header",
                )
                yield DataTable(id="game-table", cursor_type="row")
        yield Footer()

    def on_mount(self) -> None:
        """Initialize tables when app mounts."""
        # Setup pattern table
        pattern_table = self.query_one("#pattern-table", DataTable)
        pattern_table.add_columns("#", "Pattern", "Count", "Avg CP", "Impact")
        self._load_patterns()

        # Setup game table
        game_table = self.query_one("#game-table", DataTable)
        game_table.add_columns("Date", "Opponent", "Result", "Time", "Opening", "Errors")
        self._load_games()

        # Focus the pattern table by default
        pattern_table.focus()

    def _load_patterns(self) -> None:
        """Load patterns into table."""
        repo = PatternRepository()
        self.patterns = repo.get_top_patterns(self.username, limit=20)

        table = self.query_one("#pattern-table", DataTable)
        table.clear()

        for i, p in enumerate(self.patterns, 1):
            name = PATTERN_NAMES.get(p.pattern_type, p.pattern_type.value)
            impact = int(p.occurrence_count * p.avg_centipawn_loss)
            table.add_row(
                str(i),
                name,
                str(p.occurrence_count),
                f"{p.avg_centipawn_loss:.0f}",
                str(impact),
                key=p.pattern_type.value,
            )

    def _load_games(self) -> None:
        """Load games into table."""
        game_repo = GameRepository()
        mistake_repo = MistakeRepository()

        self.games = game_repo.get_all(self.username, analyzed_only=True, limit=100)

        table = self.query_one("#game-table", DataTable)
        table.clear()

        for game in self.games:
            # Count mistakes
            mistakes = mistake_repo.get_by_game(game.id)
            error_count = len(mistakes)

            # Format date
            date_str = str(game.played_at)[:10] if game.played_at else "?"

            # Format result
            result_map = {
                GameResult.WIN: "Win",
                GameResult.LOSS: "Loss",
                GameResult.DRAW: "Draw",
            }
            result = result_map.get(game.player_result, "?")

            # Truncate opening
            opening = game.opening_name or game.opening_eco or "?"
            if len(opening) > 20:
                opening = opening[:17] + "..."

            table.add_row(
                date_str,
                game.opponent_username or "?",
                result,
                game.time_control or "?",
                opening,
                str(error_count) if error_count > 0 else "-",
                key=game.id,
            )

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Handle row selection in either table."""
        if event.row_key is None:
            return

        table_id = event.data_table.id

        if table_id == "pattern-table":
            self._open_pattern_detail(event.row_key.value)
        elif table_id == "game-table":
            self._open_game_detail(event.row_key.value)

    def _open_pattern_detail(self, pattern_type_str: str) -> None:
        """Open pattern detail screen."""
        try:
            category = PatternCategory(pattern_type_str)
            from caissa.tui.screens.pattern_detail import PatternDetailScreen

            self.push_screen(PatternDetailScreen(category, self.username))
        except ValueError:
            self.notify(f"Unknown pattern: {pattern_type_str}", severity="error")

    def _open_game_detail(self, game_id: str) -> None:
        """Open game detail screen."""
        game = next((g for g in self.games if g.id == game_id), None)
        if game:
            from caissa.tui.screens.game_detail import GameDetailScreen

            self.push_screen(GameDetailScreen(game))
        else:
            self.notify(f"Game not found: {game_id}", severity="error")

    def action_show_patterns(self) -> None:
        """Switch to patterns tab."""
        self.query_one(TabbedContent).active = "patterns-tab"
        self.query_one("#pattern-table", DataTable).focus()

    def action_show_games(self) -> None:
        """Switch to games tab."""
        self.query_one(TabbedContent).active = "games-tab"
        self.query_one("#game-table", DataTable).focus()

    def action_refresh(self) -> None:
        """Refresh current view."""
        tabs = self.query_one(TabbedContent)
        if tabs.active == "patterns-tab":
            self._load_patterns()
            self.notify("Patterns refreshed")
        else:
            self._load_games()
            self.notify("Games refreshed")

    def action_show_help(self) -> None:
        """Show help notification."""
        self.notify(
            "[b]p[/b]=Patterns  [b]g[/b]=Games  [b]r[/b]=Refresh  "
            "[b]Enter[/b]=Open  [b]Esc[/b]=Back  [b]q[/b]=Quit",
            title="Keyboard Shortcuts",
            timeout=5,
        )


def run() -> None:
    """Run the Caissa TUI application."""
    app = CaissaApp()
    app.run()


if __name__ == "__main__":
    run()
