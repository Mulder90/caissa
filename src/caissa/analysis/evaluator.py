"""Position evaluator - combines parsing, engine analysis, and book lookup."""

from collections.abc import Callable

import chess

from caissa.analysis.book import OpeningBook
from caissa.analysis.stockfish import StockfishAnalyzer, eval_to_player_perspective
from caissa.core.config import get_config
from caissa.core.models import Game, MoveQuality, Phase, Position
from caissa.extraction.parser import parse_pgn
from caissa.extraction.phase import detect_phase


class PositionEvaluator:
    """Evaluates positions in a game using Stockfish."""

    def __init__(
        self,
        stockfish: StockfishAnalyzer | None = None,
        book: OpeningBook | None = None,
    ):
        """Initialize the evaluator.

        Args:
            stockfish: Stockfish analyzer (created if None)
            book: Opening book (created if None)
        """
        self._own_stockfish = stockfish is None
        self._own_book = book is None

        self.stockfish = stockfish or StockfishAnalyzer()
        self.book = book

        # Try to create book, but don't fail if it doesn't exist
        if self._own_book:
            try:
                self.book = OpeningBook()
            except FileNotFoundError:
                self.book = None

        self.config = get_config()

    def classify_move(self, eval_drop: float, is_best: bool) -> MoveQuality:
        """Classify move quality based on evaluation drop.

        Args:
            eval_drop: Evaluation drop in centipawns (positive = loss)
            is_best: Whether this was the engine's best move

        Returns:
            MoveQuality classification
        """
        if is_best:
            return MoveQuality.BEST

        if eval_drop >= self.config.analysis.blunder_threshold:
            return MoveQuality.BLUNDER
        elif eval_drop >= self.config.analysis.mistake_threshold:
            return MoveQuality.MISTAKE
        elif eval_drop >= self.config.analysis.inaccuracy_threshold:
            return MoveQuality.INACCURACY
        else:
            return MoveQuality.GOOD

    def evaluate_game(
        self,
        game: Game,
        depth: int | None = None,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> list[Position]:
        """Evaluate all positions in a game.

        Args:
            game: Game to evaluate
            depth: Stockfish depth (uses config default if None)
            progress_callback: Called with (current, total) for progress

        Returns:
            List of Position objects with evaluations
        """
        if depth is None:
            depth = self.config.stockfish.depth

        # Parse the PGN
        parsed_positions = parse_pgn(game.pgn, game.player_color)

        if not parsed_positions:
            return []

        positions: list[Position] = []
        prev_eval: float | None = None
        total = len(parsed_positions)

        for i, parsed in enumerate(parsed_positions):
            board = chess.Board(parsed.fen)
            phase = detect_phase(board)

            # Check if this is a book position (for opening moves)
            is_book_move = False
            if self.book and phase == Phase.OPENING and parsed.move_uci:
                is_book_move = self.book.is_book_move(board, parsed.move_uci)

            # Get engine evaluation
            engine_eval = self.stockfish.analyze_position(board, depth)

            # Convert to player's perspective
            eval_cp = eval_to_player_perspective(engine_eval.eval_cp, game.player_color)

            # Calculate evaluation before this move (from previous position)
            eval_before = prev_eval

            # For player's moves, we need the eval after the move
            eval_after: float | None = None
            eval_drop: float | None = None
            best_move_san: str | None = None
            best_move_uci: str | None = None
            move_quality: MoveQuality | None = None

            if parsed.is_player_move and parsed.move_uci:
                # Make the move and evaluate the resulting position
                board_after = board.copy()
                board_after.push_uci(parsed.move_uci)
                eval_after_move = self.stockfish.analyze_position(board_after, depth)
                eval_after = eval_to_player_perspective(eval_after_move.eval_cp, game.player_color)

                # Calculate eval drop
                if eval_before is not None:
                    eval_drop = eval_before - eval_after
                    if eval_drop < 0:
                        eval_drop = 0  # Improvement is not a drop

                # Best move info
                best_move_uci = engine_eval.best_move_uci
                best_move_san = engine_eval.best_move_san

                # Classify the move
                is_best = parsed.move_uci == best_move_uci
                move_quality = self.classify_move(eval_drop or 0, is_best)

                # Book moves are always "best" in opening
                if is_book_move and phase == Phase.OPENING:
                    move_quality = MoveQuality.BEST

            # Create Position object
            position = Position(
                id=None,
                game_id=game.id,
                ply=parsed.ply,
                fen=parsed.fen,
                move_san=parsed.move_san,
                move_uci=parsed.move_uci,
                is_player_move=parsed.is_player_move,
                phase=phase,
                clock_seconds=parsed.clock_seconds,
                time_spent=parsed.time_spent,
                eval_before=eval_before,
                eval_after=eval_after if parsed.is_player_move else None,
                eval_drop=eval_drop,
                best_move_san=best_move_san,
                best_move_uci=best_move_uci,
                move_quality=move_quality,
            )
            positions.append(position)

            # Update previous eval for next iteration
            prev_eval = eval_cp

            if progress_callback:
                progress_callback(i + 1, total)

        return positions

    def close(self) -> None:
        """Close resources."""
        if self._own_stockfish:
            self.stockfish.close()
        if self._own_book and self.book:
            self.book.close()

    def __enter__(self) -> "PositionEvaluator":
        """Context manager entry."""
        return self

    def __exit__(self, *args) -> None:
        """Context manager exit."""
        self.close()
