"""Chess board widget for TUI display."""

import chess
from rich.text import Text
from textual.reactive import reactive
from textual.widget import Widget

# Unicode chess pieces
PIECES = {
    "K": "\u265a",  # King
    "Q": "\u265b",  # Queen
    "R": "\u265c",  # Rook
    "B": "\u265d",  # Bishop
    "N": "\u265e",  # Knight
    "P": "\u265f",  # Pawn
    "k": "\u265a",  # King
    "q": "\u265b",  # Queen
    "r": "\u265c",  # Rook
    "b": "\u265d",  # Bishop
    "n": "\u265e",  # Knight
    "p": "\u265f",  # Pawn
}

# Chess board colors
LIGHT_SQUARE = "grey82"  # Light tan/cream color
DARK_SQUARE = "dark_green"  # Dark green like chess.com
HIGHLIGHT_PLAYED = "dark_orange3"  # Orange for played move
HIGHLIGHT_BEST = "chartreuse3"  # Bright green for best move


class ChessBoard(Widget):
    """A widget that displays a chess board from a FEN string."""

    DEFAULT_CSS = """
    ChessBoard {
        width: auto;
        height: auto;
        min-width: 30;
        min-height: 10;
    }
    """

    fen: reactive[str] = reactive(chess.STARTING_FEN)
    highlight_from: reactive[str | None] = reactive(None)
    highlight_to: reactive[str | None] = reactive(None)
    highlight_best_from: reactive[str | None] = reactive(None)
    highlight_best_to: reactive[str | None] = reactive(None)
    flipped: reactive[bool] = reactive(False)

    def __init__(
        self,
        fen: str = chess.STARTING_FEN,
        highlight_from: str | None = None,
        highlight_to: str | None = None,
        highlight_best_from: str | None = None,
        highlight_best_to: str | None = None,
        flipped: bool = False,
        **kwargs,
    ) -> None:
        super().__init__(**kwargs)
        self.fen = fen
        self.highlight_from = highlight_from
        self.highlight_to = highlight_to
        self.highlight_best_from = highlight_best_from
        self.highlight_best_to = highlight_best_to
        self.flipped = flipped

    def render(self) -> Text:
        """Render the chess board."""
        try:
            board = chess.Board(self.fen)
        except ValueError:
            return Text("Invalid FEN")

        # Parse highlight squares
        hl_from = self._parse_square(self.highlight_from)
        hl_to = self._parse_square(self.highlight_to)
        best_from = self._parse_square(self.highlight_best_from)
        best_to = self._parse_square(self.highlight_best_to)

        lines = []
        files = "abcdefgh" if not self.flipped else "hgfedcba"
        ranks = range(7, -1, -1) if not self.flipped else range(8)

        # Top file labels (3 chars per file to match square width)
        lines.append(Text("    a  b  c  d  e  f  g  h"))

        for rank in ranks:
            rank_num = str(rank + 1)
            line = Text(f"{rank_num}  ")

            for file_char in files:
                file_num = ord(file_char) - ord("a")
                square = chess.square(file_num, rank)
                piece = board.piece_at(square)
                is_light = (file_num + rank) % 2 == 1

                # Determine background color
                if square == hl_from or square == hl_to:
                    bg_color = HIGHLIGHT_PLAYED
                elif square == best_from or square == best_to:
                    bg_color = HIGHLIGHT_BEST
                else:
                    bg_color = LIGHT_SQUARE if is_light else DARK_SQUARE

                # Each square is 3 chars wide with centered piece
                if piece:
                    char = f" {PIECES.get(piece.symbol(), '?')} "
                    if piece.color == chess.WHITE:
                        style = f"bold white on {bg_color}"
                    else:
                        style = f"bold black on {bg_color}"
                else:
                    char = "   "
                    style = f"on {bg_color}"

                line.append(char, style=style)

            line.append(f"  {rank_num}")
            lines.append(line)

        # Bottom file labels
        lines.append(Text("    a  b  c  d  e  f  g  h"))

        # Combine all lines
        result = Text()
        for i, line in enumerate(lines):
            result.append_text(line)
            if i < len(lines) - 1:
                result.append("\n")

        return result

    def _parse_square(self, square_name: str | None) -> int | None:
        """Parse a square name like 'e4' into a square index."""
        if not square_name or len(square_name) != 2:
            return None
        try:
            return chess.parse_square(square_name)
        except ValueError:
            return None

    def update_position(
        self,
        fen: str,
        move_uci: str | None = None,
        best_move_uci: str | None = None,
    ) -> None:
        """Update the board position with optional move highlighting."""
        self.fen = fen

        # Parse played move for highlighting
        if move_uci and len(move_uci) >= 4:
            self.highlight_from = move_uci[:2]
            self.highlight_to = move_uci[2:4]
        else:
            self.highlight_from = None
            self.highlight_to = None

        # Parse best move for highlighting
        if best_move_uci and len(best_move_uci) >= 4:
            self.highlight_best_from = best_move_uci[:2]
            self.highlight_best_to = best_move_uci[2:4]
        else:
            self.highlight_best_from = None
            self.highlight_best_to = None
