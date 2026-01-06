"""Game phase detection (opening, middlegame, endgame)."""

import chess

from caissa.core.models import Phase

# Piece weights for phase calculation
# Based on the idea that queens and rooks indicate middlegame,
# and their absence indicates endgame
PHASE_WEIGHTS = {
    chess.QUEEN: 4,
    chess.ROOK: 2,
    chess.BISHOP: 1,
    chess.KNIGHT: 1,
}

# Maximum phase score (2 queens + 4 rooks + 4 bishops + 4 knights)
MAX_PHASE = 2 * 4 + 4 * 2 + 4 * 1 + 4 * 1  # = 24


def calculate_phase_score(board: chess.Board) -> int:
    """Calculate a phase score based on remaining pieces.

    Higher score = more pieces = earlier in the game.
    """
    phase = 0
    for piece_type, weight in PHASE_WEIGHTS.items():
        phase += len(board.pieces(piece_type, chess.WHITE)) * weight
        phase += len(board.pieces(piece_type, chess.BLACK)) * weight
    return phase


def detect_phase(board: chess.Board) -> Phase:
    """Detect the current game phase.

    Phases:
    - Opening: First ~10-15 moves, pieces still developing
    - Middlegame: Active piece play, material still present
    - Endgame: Reduced material, typically king activity important

    The detection uses a combination of:
    1. Move number (fullmove_number)
    2. Material on the board (phase score)
    """
    move_number = board.fullmove_number
    phase_score = calculate_phase_score(board)
    phase_pct = phase_score / MAX_PHASE

    # Opening: Early moves with most pieces still on board
    if move_number <= 10:
        return Phase.OPENING

    # Opening can extend if pieces haven't been traded much
    if move_number <= 15 and phase_pct > 0.8:
        return Phase.OPENING

    # Endgame: Significant material reduction
    # Less than 30% of minor pieces/rooks/queens remaining
    if phase_pct < 0.3:
        return Phase.ENDGAME

    # Special case: No queens = likely endgame even with more material
    white_queens = len(board.pieces(chess.QUEEN, chess.WHITE))
    black_queens = len(board.pieces(chess.QUEEN, chess.BLACK))
    if white_queens == 0 and black_queens == 0 and phase_pct < 0.5:
        return Phase.ENDGAME

    # Everything else is middlegame
    return Phase.MIDDLEGAME


def is_opening(board: chess.Board) -> bool:
    """Quick check if position is in opening phase."""
    return detect_phase(board) == Phase.OPENING


def is_endgame(board: chess.Board) -> bool:
    """Quick check if position is in endgame phase."""
    return detect_phase(board) == Phase.ENDGAME


def get_material_count(board: chess.Board) -> dict[str, int]:
    """Get material count for both sides.

    Returns dict with keys: white_pawns, white_knights, etc.
    """
    material = {}
    piece_names = {
        chess.PAWN: "pawns",
        chess.KNIGHT: "knights",
        chess.BISHOP: "bishops",
        chess.ROOK: "rooks",
        chess.QUEEN: "queens",
    }

    for color_name, color in [("white", chess.WHITE), ("black", chess.BLACK)]:
        for piece_type, name in piece_names.items():
            material[f"{color_name}_{name}"] = len(board.pieces(piece_type, color))

    return material


def get_material_balance(board: chess.Board) -> int:
    """Get material balance in centipawns from white's perspective.

    Uses standard piece values:
    - Pawn = 100
    - Knight = 320
    - Bishop = 330
    - Rook = 500
    - Queen = 900
    """
    piece_values = {
        chess.PAWN: 100,
        chess.KNIGHT: 320,
        chess.BISHOP: 330,
        chess.ROOK: 500,
        chess.QUEEN: 900,
    }

    balance = 0
    for piece_type, value in piece_values.items():
        white_count = len(board.pieces(piece_type, chess.WHITE))
        black_count = len(board.pieces(piece_type, chess.BLACK))
        balance += (white_count - black_count) * value

    return balance
