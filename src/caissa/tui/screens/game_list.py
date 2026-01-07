"""Game list screen for TUI."""

from datetime import datetime

from textual.app import ComposeResult
from textual.containers import Container
from textual.widgets import DataTable, Static

from caissa.core.models import Game, GameResult
from caissa.persistence.repository import GameRepository, MistakeRepository


class GameListScreen(Container):
    """Screen showing list of analyzed games."""

    DEFAULT_CSS = """
    GameListScreen {
        height: 100%;
        width: 100%;
        layout: vertical;
    }

    GameListScreen #game-header {
        height: 3;
        width: 100%;
        padding: 1;
        background: $primary;
        color: $text;
        text-style: bold;
    }

    GameListScreen #game-table {
        height: 1fr;
        width: 100%;
    }
    """

    def __init__(self, username: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self.username = username
        self.games: list[Game] = []

    def compose(self) -> ComposeResult:
        """Create the game list layout."""
        yield Static(f"Games for {self.username}", id="game-header")
        yield DataTable(id="game-table", cursor_type="row")

    def on_mount(self) -> None:
        """Load games when mounted."""
        table = self.query_one("#game-table", DataTable)
        table.add_columns(
            "Date", "Opponent", "Result", "Rating", "Time", "Opening", "Mistakes"
        )
        self._load_games()

    def _load_games(self) -> None:
        """Load games from database."""
        game_repo = GameRepository()
        mistake_repo = MistakeRepository()

        self.games = game_repo.get_all(
            self.username,
            analyzed_only=True,
            limit=100,
        )

        # Get mistake counts for each game
        mistake_counts: dict[str, int] = {}
        for game in self.games:
            mistakes = mistake_repo.get_by_game(game.id)
            mistake_counts[game.id] = len(mistakes)

        table = self.query_one("#game-table", DataTable)
        table.clear()

        for game in self.games:
            # Format date
            if isinstance(game.played_at, datetime):
                date_str = game.played_at.strftime("%Y-%m-%d")
            else:
                date_str = str(game.played_at)[:10]

            # Format result with color hint
            result_map = {
                GameResult.WIN: "[green]Win[/green]",
                GameResult.LOSS: "[red]Loss[/red]",
                GameResult.DRAW: "[yellow]Draw[/yellow]",
            }
            result_str = result_map.get(game.player_result, "?")

            # Rating difference
            rating_diff = ""
            if game.player_rating and game.opponent_rating:
                diff = game.opponent_rating - game.player_rating
                if diff > 0:
                    rating_diff = f"+{diff}"
                else:
                    rating_diff = str(diff)

            # Opening (truncate if too long)
            opening = game.opening_name or game.opening_eco or "?"
            if len(opening) > 25:
                opening = opening[:22] + "..."

            # Time control
            time_ctrl = game.time_control or "?"

            # Mistake count
            mistake_count = mistake_counts.get(game.id, 0)
            mistake_str = str(mistake_count) if mistake_count > 0 else "-"

            table.add_row(
                date_str,
                game.opponent_username or "?",
                result_str,
                rating_diff,
                time_ctrl,
                opening,
                mistake_str,
                key=game.id,
            )

    def on_data_table_row_selected(self, event: DataTable.RowSelected) -> None:
        """Handle game selection."""
        if event.row_key is None:
            return

        game_id = event.row_key.value
        # Find the game
        game = next((g for g in self.games if g.id == game_id), None)
        if game:
            from caissa.tui.screens.game_detail import GameDetailScreen

            self.app.push_screen(GameDetailScreen(game))

    def action_refresh(self) -> None:
        """Refresh the game list."""
        self._load_games()
