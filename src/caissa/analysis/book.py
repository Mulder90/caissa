"""Opening book lookup using Polyglot format."""

from pathlib import Path

import chess
import chess.polyglot

from caissa.core.config import get_config


class OpeningBook:
    """Polyglot opening book reader."""

    def __init__(self, path: str | Path | None = None):
        """Initialize the opening book.

        Args:
            path: Path to .bin file (uses config default if None)
        """
        if path is None:
            config = get_config()
            path = config.books.path

        self.path = Path(path)
        self._reader: chess.polyglot.MemoryMappedReader | None = None

    def _get_reader(self) -> chess.polyglot.MemoryMappedReader:
        """Get or create the book reader."""
        if self._reader is None:
            if not self.path.exists():
                raise FileNotFoundError(
                    f"Opening book not found: {self.path}\nRun 'caissa init' to download it."
                )
            self._reader = chess.polyglot.open_reader(self.path)
        return self._reader

    def lookup(self, board: chess.Board | str) -> list[chess.polyglot.Entry]:
        """Look up all book moves for a position.

        Args:
            board: Chess board or FEN string

        Returns:
            List of book entries sorted by weight (popularity)
        """
        if isinstance(board, str):
            board = chess.Board(board)

        try:
            reader = self._get_reader()
            entries = list(reader.find_all(board))
            # Sort by weight (highest first)
            entries.sort(key=lambda e: e.weight, reverse=True)
            return entries
        except Exception:
            return []

    def get_best_move(self, board: chess.Board | str) -> chess.Move | None:
        """Get the most popular book move for a position.

        Args:
            board: Chess board or FEN string

        Returns:
            Best book move or None if not in book
        """
        entries = self.lookup(board)
        if entries:
            return entries[0].move
        return None

    def is_book_move(self, board: chess.Board | str, move: chess.Move | str) -> bool:
        """Check if a move is in the opening book.

        Args:
            board: Position before the move
            move: Move to check (Move object or UCI string)

        Returns:
            True if the move is in the book
        """
        if isinstance(board, str):
            board = chess.Board(board)
        if isinstance(move, str):
            move = chess.Move.from_uci(move)

        entries = self.lookup(board)
        book_moves = {e.move for e in entries}
        return move in book_moves

    def get_book_deviation(
        self,
        board: chess.Board | str,
        move: chess.Move | str,
    ) -> tuple[bool, chess.Move | None]:
        """Check if a move deviates from book and get best book move.

        Args:
            board: Position before the move
            move: Move played

        Returns:
            Tuple of (is_deviation, best_book_move)
            is_deviation is True if move is not in book
            best_book_move is None if position is not in book at all
        """
        if isinstance(board, str):
            board = chess.Board(board)
        if isinstance(move, str):
            move = chess.Move.from_uci(move)

        entries = self.lookup(board)

        if not entries:
            # Position not in book
            return False, None

        best_book_move = entries[0].move
        is_in_book = move in {e.move for e in entries}

        return not is_in_book, best_book_move

    def close(self) -> None:
        """Close the book reader."""
        if self._reader is not None:
            self._reader.close()
            self._reader = None

    def __enter__(self) -> "OpeningBook":
        """Context manager entry."""
        return self

    def __exit__(self, *args) -> None:
        """Context manager exit."""
        self.close()


def is_in_opening_book(board: chess.Board, move: chess.Move) -> bool:
    """Quick check if a move is in the default opening book.

    Convenience function for one-off checks.
    """
    with OpeningBook() as book:
        return book.is_book_move(board, move)
