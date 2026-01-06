"""Tactical pattern detection for chess positions."""

import chess

from caissa.core.models import PatternCategory, Position, TacticalMotif


def detect_fork(board: chess.Board, move: chess.Move) -> TacticalMotif | None:
    """Detect if a move creates a fork (attacks 2+ valuable pieces).

    A fork is when a piece attacks two or more enemy pieces simultaneously,
    especially when one of them is higher value than the attacker.
    """
    # Make the move on a copy of the board
    test_board = board.copy()
    test_board.push(move)

    attacking_square = move.to_square
    attacking_piece = test_board.piece_at(attacking_square)

    if attacking_piece is None:
        return None

    # Get all squares attacked by the moved piece
    attacks = test_board.attacks(attacking_square)

    # Find valuable pieces being attacked
    targets = []
    target_squares = []

    for square in attacks:
        piece = test_board.piece_at(square)
        if piece is not None and piece.color != attacking_piece.color:
            piece_name = chess.piece_name(piece.piece_type)
            # Consider valuable targets: king, queen, rook, minor pieces
            if piece.piece_type in (
                chess.KING,
                chess.QUEEN,
                chess.ROOK,
                chess.BISHOP,
                chess.KNIGHT,
            ):
                targets.append(piece_name)
                target_squares.append(chess.square_name(square))

    # A fork attacks at least 2 valuable pieces
    if len(targets) >= 2:
        # Extra value if attacking king + another piece (royal fork)
        return TacticalMotif(
            type="fork",
            attacking_piece=chess.piece_name(attacking_piece.piece_type),
            attacking_square=chess.square_name(attacking_square),
            target_squares=target_squares,
            target_pieces=targets,
        )

    return None


def detect_pin(board: chess.Board, move: chess.Move) -> TacticalMotif | None:
    """Detect if a move creates a pin.

    A pin is when a piece attacks an enemy piece that cannot move without
    exposing a more valuable piece behind it (usually the king for absolute pins).
    """
    test_board = board.copy()
    test_board.push(move)

    attacking_square = move.to_square
    attacking_piece = test_board.piece_at(attacking_square)

    if attacking_piece is None:
        return None

    # Pins are typically created by sliding pieces (bishop, rook, queen)
    if attacking_piece.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        return None

    # Check rays from the attacking piece
    opponent_king_square = test_board.king(not attacking_piece.color)
    if opponent_king_square is None:
        return None

    # Get the ray between attacker and king
    ray = chess.ray(attacking_square, opponent_king_square)
    if not ray:
        return None

    # Check if there's exactly one piece between attacker and king
    pieces_in_ray = []
    for square in chess.SquareSet(ray):
        if square == attacking_square or square == opponent_king_square:
            continue
        piece = test_board.piece_at(square)
        if piece is not None:
            pieces_in_ray.append((square, piece))

    # A pin has exactly one piece between attacker and king (the pinned piece)
    if len(pieces_in_ray) == 1:
        pinned_square, pinned_piece = pieces_in_ray[0]
        # The pinned piece must be the opponent's
        if pinned_piece.color != attacking_piece.color:
            return TacticalMotif(
                type="pin",
                attacking_piece=chess.piece_name(attacking_piece.piece_type),
                attacking_square=chess.square_name(attacking_square),
                target_squares=[
                    chess.square_name(pinned_square),
                    chess.square_name(opponent_king_square),
                ],
                target_pieces=[chess.piece_name(pinned_piece.piece_type), "king"],
            )

    return None


def detect_skewer(board: chess.Board, move: chess.Move) -> TacticalMotif | None:
    """Detect if a move creates a skewer.

    A skewer is the reverse of a pin - a more valuable piece is attacked and
    when it moves, a less valuable piece behind it is exposed.
    """
    test_board = board.copy()
    test_board.push(move)

    attacking_square = move.to_square
    attacking_piece = test_board.piece_at(attacking_square)

    if attacking_piece is None:
        return None

    # Skewers are typically created by sliding pieces
    if attacking_piece.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        return None

    # Check all 8 directions for sliding attacks
    for direction in [1, -1, 8, -8, 7, -7, 9, -9]:
        # Only check valid directions for the piece type
        if attacking_piece.piece_type == chess.BISHOP and direction in [1, -1, 8, -8]:
            continue
        if attacking_piece.piece_type == chess.ROOK and direction in [7, -7, 9, -9]:
            continue

        pieces_in_line = []
        current_square = attacking_square

        while True:
            current_square += direction
            if not 0 <= current_square < 64:
                break
            # Check for wrap-around on files
            file_diff = abs((current_square % 8) - ((current_square - direction) % 8))
            if file_diff > 1:
                break

            piece = test_board.piece_at(current_square)
            if piece is not None:
                if piece.color != attacking_piece.color:
                    pieces_in_line.append((current_square, piece))
                else:
                    break  # Own piece blocks the line

            if len(pieces_in_line) >= 2:
                break

        # Skewer: first piece is more valuable than second
        if len(pieces_in_line) >= 2:
            first_square, first_piece = pieces_in_line[0]
            second_square, second_piece = pieces_in_line[1]

            piece_values = {
                chess.PAWN: 1,
                chess.KNIGHT: 3,
                chess.BISHOP: 3,
                chess.ROOK: 5,
                chess.QUEEN: 9,
                chess.KING: 100,
            }

            if piece_values.get(first_piece.piece_type, 0) > piece_values.get(
                second_piece.piece_type, 0
            ):
                return TacticalMotif(
                    type="skewer",
                    attacking_piece=chess.piece_name(attacking_piece.piece_type),
                    attacking_square=chess.square_name(attacking_square),
                    target_squares=[
                        chess.square_name(first_square),
                        chess.square_name(second_square),
                    ],
                    target_pieces=[
                        chess.piece_name(first_piece.piece_type),
                        chess.piece_name(second_piece.piece_type),
                    ],
                )

    return None


def detect_hanging_piece(board: chess.Board) -> list[tuple[str, str]]:
    """Detect undefended pieces that can be captured.

    Returns a list of (square_name, piece_name) for hanging pieces.
    """
    hanging = []
    side_to_move = board.turn

    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is None or piece.color != side_to_move:
            continue

        # Skip pawns and king
        if piece.piece_type in (chess.PAWN, chess.KING):
            continue

        # Check if the piece is attacked
        if board.is_attacked_by(not side_to_move, square):
            # Check if it's defended
            if not board.is_attacked_by(side_to_move, square):
                hanging.append((chess.square_name(square), chess.piece_name(piece.piece_type)))

    return hanging


def detect_missed_mate(board: chess.Board, best_move: chess.Move, depth: int = 3) -> bool:
    """Check if the best move leads to a forced mate.

    This is a simplified check - the evaluator already provides mate scores,
    so this is used for additional context.
    """
    test_board = board.copy()
    test_board.push(best_move)

    # Check if it's checkmate immediately
    if test_board.is_checkmate():
        return True

    # For deeper mates, we rely on the engine evaluation
    # which is already available in the Position.eval_before
    return False


def classify_tactical_pattern(
    position: Position,
    board: chess.Board,
) -> tuple[PatternCategory | None, TacticalMotif | None]:
    """Classify the tactical pattern of a missed opportunity.

    Args:
        position: The analyzed position with best move info
        board: The board state before the move was played

    Returns:
        Tuple of (pattern category, tactical motif) or (None, None) if no pattern detected
    """
    if not position.best_move_uci:
        return None, None

    try:
        best_move = chess.Move.from_uci(position.best_move_uci)
    except ValueError:
        return None, None

    # Check for missed mate (from eval)
    if position.eval_before is not None and abs(position.eval_before) > 9000:
        return PatternCategory.MISSED_MATE, TacticalMotif(
            type="mate",
            attacking_piece=None,
            attacking_square=None,
            target_squares=[],
            target_pieces=["king"],
        )

    # Check for fork
    fork = detect_fork(board, best_move)
    if fork:
        return PatternCategory.MISSED_FORK, fork

    # Check for pin
    pin = detect_pin(board, best_move)
    if pin:
        return PatternCategory.MISSED_PIN, pin

    # Check for skewer
    skewer = detect_skewer(board, best_move)
    if skewer:
        return PatternCategory.MISSED_SKEWER, skewer

    # Check for hanging pieces in the position
    hanging = detect_hanging_piece(board)
    if hanging:
        return PatternCategory.HANGING_PIECE, TacticalMotif(
            type="hanging",
            attacking_piece=None,
            attacking_square=None,
            target_squares=[h[0] for h in hanging],
            target_pieces=[h[1] for h in hanging],
        )

    # Generic tactical miss
    if position.eval_drop and position.eval_drop >= 200:
        return PatternCategory.MISSED_TACTIC, None

    return None, None
