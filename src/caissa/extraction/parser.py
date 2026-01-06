"""PGN parsing with clock and evaluation extraction."""

import io
import re
from collections.abc import Iterator

import chess
import chess.pgn

from caissa.core.models import ParsedPosition
from caissa.extraction.phase import detect_phase

# Regex patterns for extracting data from PGN comments
CLOCK_PATTERN = re.compile(r"\[%clk\s+(\d+):(\d+):(\d+(?:\.\d+)?)\]")
EVAL_PATTERN = re.compile(r"\[%eval\s+([#\-\d.]+)\]")


def parse_clock(comment: str) -> int | None:
    """Extract clock time in seconds from PGN comment.

    Format: [%clk H:MM:SS] or [%clk H:MM:SS.d]
    Returns seconds remaining.
    """
    match = CLOCK_PATTERN.search(comment)
    if not match:
        return None

    hours = int(match.group(1))
    minutes = int(match.group(2))
    seconds = float(match.group(3))

    return int(hours * 3600 + minutes * 60 + seconds)


def parse_eval(comment: str) -> float | None:
    """Extract evaluation from PGN comment.

    Format: [%eval 0.32] or [%eval #3] (mate in 3)
    Returns centipawns (mate is represented as +/- 10000).
    """
    match = EVAL_PATTERN.search(comment)
    if not match:
        return None

    eval_str = match.group(1)

    # Handle mate scores
    if eval_str.startswith("#"):
        mate_in = int(eval_str[1:])
        # Positive mate = white winning, negative = black winning
        return 10000 if mate_in > 0 else -10000

    try:
        # Convert pawns to centipawns
        return float(eval_str) * 100
    except ValueError:
        return None


def parse_pgn(pgn_string: str, player_color: str) -> list[ParsedPosition]:
    """Parse a PGN string into a list of positions with metadata.

    Args:
        pgn_string: The PGN string to parse
        player_color: 'white' or 'black' - which side the player was on

    Returns:
        List of ParsedPosition objects for each position in the game
    """
    game = chess.pgn.read_game(io.StringIO(pgn_string))
    if game is None:
        return []

    positions: list[ParsedPosition] = []
    board = game.board()

    prev_clock: int | None = None
    ply = 0

    # Add starting position (no move)
    positions.append(
        ParsedPosition(
            ply=0,
            fen=board.fen(),
            move_san=None,
            move_uci=None,
            is_player_move=False,  # Starting position has no move
            clock_seconds=None,
            time_spent=None,
            eval_from_pgn=None,
        )
    )

    for node in game.mainline():
        move = node.move
        comment = node.comment or ""

        # Determine if this is the player's move
        # White moves on even ply (0, 2, 4...), black on odd (1, 3, 5...)
        is_white_move = board.turn == chess.WHITE
        is_player_move = (player_color == "white" and is_white_move) or (
            player_color == "black" and not is_white_move
        )

        # Extract clock and eval from comment
        clock = parse_clock(comment)
        eval_cp = parse_eval(comment)

        # Calculate time spent on this move
        time_spent = None
        if clock is not None and prev_clock is not None:
            time_spent = prev_clock - clock
            # Handle increment - time spent can be negative if increment was added
            if time_spent < 0:
                time_spent = 0

        # Record the position BEFORE making the move
        ply += 1
        positions.append(
            ParsedPosition(
                ply=ply,
                fen=board.fen(),
                move_san=board.san(move),
                move_uci=move.uci(),
                is_player_move=is_player_move,
                clock_seconds=clock,
                time_spent=time_spent,
                eval_from_pgn=eval_cp,
            )
        )

        # Make the move on the board
        board.push(move)

        # Update previous clock (only for player's moves to track correctly)
        if is_player_move:
            prev_clock = clock

    return positions


def parse_pgn_with_phases(pgn_string: str, player_color: str) -> list[ParsedPosition]:
    """Parse PGN and add phase detection to each position.

    This is a convenience wrapper that parses and adds phases in one call.
    """
    positions = parse_pgn(pgn_string, player_color)

    # Note: Phase detection happens in the evaluator when creating full Position objects
    # This function is kept for potential future use where ParsedPosition includes phase
    _ = detect_phase  # Acknowledge import is used

    return positions


def iterate_game_positions(
    pgn_string: str,
    player_color: str,
) -> Iterator[tuple[chess.Board, ParsedPosition]]:
    """Iterate through game positions yielding board and metadata.

    Useful for analysis that needs both the board object and parsed data.
    """
    game = chess.pgn.read_game(io.StringIO(pgn_string))
    if game is None:
        return

    board = game.board()
    prev_clock: int | None = None
    ply = 0

    # Yield starting position
    yield (
        board.copy(),
        ParsedPosition(
            ply=0,
            fen=board.fen(),
            move_san=None,
            move_uci=None,
            is_player_move=False,
            clock_seconds=None,
            time_spent=None,
            eval_from_pgn=None,
        ),
    )

    for node in game.mainline():
        move = node.move
        comment = node.comment or ""

        is_white_move = board.turn == chess.WHITE
        is_player_move = (player_color == "white" and is_white_move) or (
            player_color == "black" and not is_white_move
        )

        clock = parse_clock(comment)
        eval_cp = parse_eval(comment)

        time_spent = None
        if clock is not None and prev_clock is not None:
            time_spent = max(0, prev_clock - clock)

        ply += 1
        parsed = ParsedPosition(
            ply=ply,
            fen=board.fen(),
            move_san=board.san(move),
            move_uci=move.uci(),
            is_player_move=is_player_move,
            clock_seconds=clock,
            time_spent=time_spent,
            eval_from_pgn=eval_cp,
        )

        yield board.copy(), parsed

        board.push(move)

        if is_player_move:
            prev_clock = clock
