"""Move list widget for TUI display."""

from textual.reactive import reactive
from textual.widgets import OptionList
from textual.widgets.option_list import Option

from caissa.core.models import MoveQuality, Position

# Quality indicators
QUALITY_INDICATORS = {
    MoveQuality.BEST: ("\u2713", "green"),  # Checkmark
    MoveQuality.GOOD: ("\u00b7", "dim"),  # Middle dot
    MoveQuality.INACCURACY: ("?!", "yellow"),
    MoveQuality.MISTAKE: ("?", "red"),
    MoveQuality.BLUNDER: ("??", "red bold"),
}


class MoveList(OptionList):
    """A widget that displays a list of moves with quality indicators."""

    DEFAULT_CSS = """
    MoveList {
        height: 100%;
        width: 100%;
    }

    MoveList > .option-list--option-highlighted {
        background: $accent;
    }
    """

    positions: reactive[list[Position]] = reactive(list, always_update=True)
    player_color: reactive[str] = reactive("white")

    def __init__(
        self,
        positions: list[Position] | None = None,
        player_color: str = "white",
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self._positions = positions or []
        self.player_color = player_color

    def on_mount(self) -> None:
        """Populate the list when mounted."""
        self._populate_moves()

    def _populate_moves(self) -> None:
        """Populate the option list with moves."""
        self.clear_options()

        for pos in self._positions:
            if pos.move_san is None:
                continue

            # Calculate move number
            move_num = (pos.ply + 1) // 2
            is_white = pos.ply % 2 == 1

            # Format move number
            if is_white:
                num_str = f"{move_num}."
            else:
                num_str = f"{move_num}..."

            # Get quality indicator
            indicator, style = QUALITY_INDICATORS.get(
                pos.move_quality, ("\u00b7", "dim")
            )

            # Mark player moves
            is_player = pos.is_player_move
            player_marker = "\u25b6 " if is_player else "  "  # Triangle marker

            # Build the display text
            display = f"{player_marker}{num_str:6} {pos.move_san:8} {indicator}"

            self.add_option(Option(display, id=str(pos.id)))

    def update_moves(self, positions: list[Position], player_color: str = "white") -> None:
        """Update the moves displayed."""
        self._positions = positions
        self.player_color = player_color
        self._populate_moves()

    def get_selected_position(self) -> Position | None:
        """Get the currently selected position."""
        if self.highlighted is None:
            return None

        try:
            idx = self.highlighted
            if 0 <= idx < len(self._positions):
                return self._positions[idx]
        except (ValueError, IndexError):
            pass

        return None
