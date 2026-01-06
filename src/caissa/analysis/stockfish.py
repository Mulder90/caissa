"""Stockfish engine wrapper for position analysis."""

from collections.abc import Callable
from pathlib import Path

import chess
import chess.engine

from caissa.core.config import get_config
from caissa.core.models import EngineEvaluation


class StockfishAnalyzer:
    """Wrapper for the Stockfish chess engine."""

    def __init__(
        self,
        path: str | Path | None = None,
        threads: int | None = None,
        hash_mb: int | None = None,
    ):
        """Initialize the Stockfish engine.

        Args:
            path: Path to Stockfish executable (auto-detected if None)
            threads: Number of threads to use
            hash_mb: Hash table size in MB
        """
        config = get_config()

        if path is None:
            sf_path = config.stockfish.find_stockfish()
            if sf_path is None:
                raise FileNotFoundError(
                    "Stockfish not found. Install it or set stockfish.path in config."
                )
            path = sf_path

        self.path = Path(path)
        self.threads = threads or config.stockfish.threads
        self.hash_mb = hash_mb or config.stockfish.hash_mb

        self._engine: chess.engine.SimpleEngine | None = None

    def _get_engine(self) -> chess.engine.SimpleEngine:
        """Get or create the engine instance."""
        if self._engine is None:
            self._engine = chess.engine.SimpleEngine.popen_uci(self.path)
            self._engine.configure(
                {
                    "Threads": self.threads,
                    "Hash": self.hash_mb,
                }
            )
        return self._engine

    def analyze_position(
        self,
        board: chess.Board | str,
        depth: int = 18,
        multipv: int = 1,
    ) -> EngineEvaluation:
        """Analyze a single position.

        Args:
            board: Chess board or FEN string
            depth: Analysis depth
            multipv: Number of principal variations to return

        Returns:
            EngineEvaluation with eval and best move
        """
        if isinstance(board, str):
            board = chess.Board(board)

        engine = self._get_engine()
        info = engine.analyse(
            board,
            chess.engine.Limit(depth=depth),
            multipv=multipv,
        )

        # Handle multipv (list) vs single (dict)
        if isinstance(info, list):
            info = info[0]

        score = info["score"].white()

        # Convert score to centipawns
        if score.is_mate():
            mate_in = score.mate()
            eval_cp = 10000 if mate_in > 0 else -10000
            eval_mate = mate_in
        else:
            eval_cp = score.score() or 0
            eval_mate = None

        pv = info.get("pv", [])
        best_move = pv[0] if pv else None

        return EngineEvaluation(
            eval_cp=eval_cp,
            eval_mate=eval_mate,
            best_move_uci=best_move.uci() if best_move else "",
            best_move_san=board.san(best_move) if best_move else None,
            pv=[m.uci() for m in pv],
            depth=info.get("depth", depth),
        )

    def analyze_batch(
        self,
        positions: list[str],
        depth: int = 18,
        progress_callback: Callable[[int, int], None] | None = None,
    ) -> list[EngineEvaluation]:
        """Analyze multiple positions.

        Args:
            positions: List of FEN strings
            depth: Analysis depth
            progress_callback: Called with (current, total) for progress tracking

        Returns:
            List of EngineEvaluation objects
        """
        results = []
        total = len(positions)

        for i, fen in enumerate(positions):
            board = chess.Board(fen)
            result = self.analyze_position(board, depth)
            results.append(result)

            if progress_callback:
                progress_callback(i + 1, total)

        return results

    def get_best_move(
        self,
        board: chess.Board | str,
        time_limit: float = 1.0,
    ) -> str | None:
        """Get the best move for a position.

        Args:
            board: Chess board or FEN string
            time_limit: Time limit in seconds

        Returns:
            Best move in UCI format
        """
        if isinstance(board, str):
            board = chess.Board(board)

        engine = self._get_engine()
        result = engine.play(board, chess.engine.Limit(time=time_limit))

        return result.move.uci() if result.move else None

    def close(self) -> None:
        """Close the engine."""
        if self._engine is not None:
            self._engine.quit()
            self._engine = None

    def __enter__(self) -> "StockfishAnalyzer":
        """Context manager entry."""
        return self

    def __exit__(self, *args) -> None:
        """Context manager exit."""
        self.close()


def eval_to_player_perspective(eval_cp: int, player_color: str) -> float:
    """Convert evaluation to be from the player's perspective.

    Args:
        eval_cp: Evaluation in centipawns (positive = white advantage)
        player_color: 'white' or 'black'

    Returns:
        Evaluation from player's perspective (positive = player advantage)
    """
    if player_color == "black":
        return -eval_cp
    return eval_cp
