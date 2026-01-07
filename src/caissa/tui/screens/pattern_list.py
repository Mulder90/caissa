"""Pattern list screen for TUI."""

from textual.app import ComposeResult
from textual.containers import Container
from textual.widgets import DataTable, Static

from caissa.core.models import Pattern, PatternCategory
from caissa.persistence.repository import PatternRepository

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


class PatternListScreen(Container):
    """Screen showing list of weakness patterns."""

    DEFAULT_CSS = """
    PatternListScreen {
        height: 100%;
        width: 100%;
        layout: vertical;
    }

    PatternListScreen #pattern-header {
        height: 3;
        width: 100%;
        padding: 1;
        background: $primary;
        color: $text;
        text-style: bold;
    }

    PatternListScreen #pattern-table {
        height: 1fr;
        width: 100%;
    }
    """

    def __init__(self, username: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self.username = username
        self.patterns: list[Pattern] = []

    def compose(self) -> ComposeResult:
        """Create the pattern list layout."""
        yield Static(f"Weakness Patterns for {self.username}", id="pattern-header")
        yield DataTable(id="pattern-table", cursor_type="row")

    def on_mount(self) -> None:
        """Load patterns when mounted."""
        table = self.query_one("#pattern-table", DataTable)
        table.add_columns("#", "Pattern", "Count", "Avg CP Loss", "Total CP Loss", "Impact")
        self._load_patterns()

    def _load_patterns(self) -> None:
        """Load patterns from database."""
        repo = PatternRepository()
        self.patterns = repo.get_top_patterns(self.username, limit=20)

        table = self.query_one("#pattern-table", DataTable)
        table.clear()

        for i, pattern in enumerate(self.patterns, 1):
            name = PATTERN_NAMES.get(pattern.pattern_type, pattern.pattern_type.value)
            impact = int(pattern.occurrence_count * pattern.avg_centipawn_loss)

            table.add_row(
                str(i),
                name,
                str(pattern.occurrence_count),
                f"{pattern.avg_centipawn_loss:.0f}",
                f"{pattern.total_centipawn_loss:.0f}",
                str(impact),
                key=pattern.pattern_type.value,
            )

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Handle pattern selection."""
        if event.row_key is None:
            return

        pattern_type = event.row_key.value
        try:
            category = PatternCategory(pattern_type)
            from caissa.tui.screens.pattern_detail import PatternDetailScreen

            self.app.push_screen(PatternDetailScreen(category, self.username))
        except ValueError:
            self.app.notify(f"Unknown pattern: {pattern_type}", severity="error")

    def action_refresh(self) -> None:
        """Refresh the pattern list."""
        self._load_patterns()
