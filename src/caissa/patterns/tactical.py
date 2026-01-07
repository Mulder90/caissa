"""Tactical pattern detection for chess positions."""

import chess

from caissa.core.models import PatternCategory, Position, TacticalMotif

# Standard piece values for evaluation
PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
    chess.KING: 100,
}


def detect_fork(board: chess.Board, move: chess.Move) -> TacticalMotif | None:
    """Detect if a move creates a winning fork (attacks 2+ valuable pieces).

    A fork is when a piece attacks two or more enemy pieces simultaneously,
    and the fork wins material (attacker is protected or targets can't all escape).
    """
    test_board = board.copy()
    test_board.push(move)

    attacking_square = move.to_square
    attacking_piece = test_board.piece_at(attacking_square)

    if attacking_piece is None:
        return None

    attacker_value = PIECE_VALUES.get(attacking_piece.piece_type, 0)
    attacks = test_board.attacks(attacking_square)

    # Find valuable pieces being attacked
    targets = []
    target_squares = []
    target_values = []

    for square in attacks:
        piece = test_board.piece_at(square)
        if piece is not None and piece.color != attacking_piece.color:
            # Consider valuable targets: king, queen, rook, minor pieces
            if piece.piece_type in (
                chess.KING,
                chess.QUEEN,
                chess.ROOK,
                chess.BISHOP,
                chess.KNIGHT,
            ):
                targets.append(chess.piece_name(piece.piece_type))
                target_squares.append(chess.square_name(square))
                target_values.append(PIECE_VALUES.get(piece.piece_type, 0))

    # A fork attacks at least 2 valuable pieces
    if len(targets) < 2:
        return None

    # Check if this fork actually wins material:
    # 1. Attacker is protected (safe to capture back)
    # 2. OR at least one target is worth more than the attacker
    # 3. OR king is one of the targets (must move, other piece lost)
    attacker_protected = test_board.is_attacked_by(
        attacking_piece.color, attacking_square
    )
    has_king_target = chess.KING in [
        test_board.piece_at(chess.parse_square(sq)).piece_type
        for sq in target_squares
        if test_board.piece_at(chess.parse_square(sq))
    ]
    max_target_value = max(target_values) if target_values else 0

    # Fork is valuable if:
    # - Attacker is protected (trade is acceptable or opponent loses piece)
    # - OR attacking piece is worth less than the best target
    # - OR king is attacked (royal fork - must respond to check)
    is_winning_fork = (
        attacker_protected or max_target_value > attacker_value or has_king_target
    )

    if not is_winning_fork:
        return None

    return TacticalMotif(
        type="fork",
        attacking_piece=chess.piece_name(attacking_piece.piece_type),
        attacking_square=chess.square_name(attacking_square),
        target_squares=target_squares,
        target_pieces=targets,
    )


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

    opponent_king_square = test_board.king(not attacking_piece.color)
    if opponent_king_square is None:
        return None

    # Check if attacker and king are on the same line (rank, file, or diagonal)
    # Use chess.between() to get ONLY squares between attacker and king
    between_bb = chess.between(attacking_square, opponent_king_square)
    if not between_bb:
        # Not on the same line (or adjacent)
        return None
    between_squares = chess.SquareSet(between_bb)

    # Verify the attacking piece can actually attack along this line
    # (bishop = diagonals only, rook = ranks/files only, queen = both)
    attacker_file = chess.square_file(attacking_square)
    attacker_rank = chess.square_rank(attacking_square)
    king_file = chess.square_file(opponent_king_square)
    king_rank = chess.square_rank(opponent_king_square)

    is_diagonal = abs(attacker_file - king_file) == abs(attacker_rank - king_rank)
    is_orthogonal = attacker_file == king_file or attacker_rank == king_rank

    if attacking_piece.piece_type == chess.BISHOP and not is_diagonal:
        return None
    if attacking_piece.piece_type == chess.ROOK and not is_orthogonal:
        return None
    # Queen can attack both ways

    # Check if there's exactly one piece between attacker and king
    pieces_between = []
    for square in between_squares:
        piece = test_board.piece_at(square)
        if piece is not None:
            pieces_between.append((square, piece))

    # A pin has exactly one piece between attacker and king (the pinned piece)
    if len(pieces_between) == 1:
        pinned_square, pinned_piece = pieces_between[0]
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

    # Define ray directions based on piece type
    if attacking_piece.piece_type == chess.BISHOP:
        directions = [(-1, -1), (-1, 1), (1, -1), (1, 1)]  # Diagonals
    elif attacking_piece.piece_type == chess.ROOK:
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]  # Orthogonals
    else:  # Queen
        directions = [
            (-1, -1), (-1, 1), (1, -1), (1, 1),  # Diagonals
            (-1, 0), (1, 0), (0, -1), (0, 1),  # Orthogonals
        ]

    attacker_file = chess.square_file(attacking_square)
    attacker_rank = chess.square_rank(attacking_square)

    for file_delta, rank_delta in directions:
        pieces_in_line = []
        current_file = attacker_file + file_delta
        current_rank = attacker_rank + rank_delta

        # Walk along the ray
        while 0 <= current_file <= 7 and 0 <= current_rank <= 7:
            current_square = chess.square(current_file, current_rank)
            piece = test_board.piece_at(current_square)

            if piece is not None:
                if piece.color != attacking_piece.color:
                    pieces_in_line.append((current_square, piece))
                    if len(pieces_in_line) >= 2:
                        break
                else:
                    break  # Own piece blocks the line

            current_file += file_delta
            current_rank += rank_delta

        # Skewer: first piece is more valuable than second
        if len(pieces_in_line) >= 2:
            first_square, first_piece = pieces_in_line[0]
            second_square, second_piece = pieces_in_line[1]

            first_value = PIECE_VALUES.get(first_piece.piece_type, 0)
            second_value = PIECE_VALUES.get(second_piece.piece_type, 0)

            if first_value > second_value:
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


def detect_opponent_hanging_piece(board: chess.Board) -> list[tuple[str, str]]:
    """Detect opponent's undefended pieces that the player could capture.

    This detects missed opportunities where the opponent left a piece hanging.

    Args:
        board: Board state with the player to move

    Returns:
        List of (square_name, piece_name) for opponent's hanging pieces.
    """
    hanging = []
    player_color = board.turn
    opponent_color = not player_color

    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is None or piece.color != opponent_color:
            continue

        # Skip pawns (usually not considered "hanging" in the tactical sense)
        # and king (can't be captured)
        if piece.piece_type in (chess.PAWN, chess.KING):
            continue

        # Check if the piece is attacked by player
        if board.is_attacked_by(player_color, square):
            # Check if it's defended by opponent
            if not board.is_attacked_by(opponent_color, square):
                hanging.append(
                    (chess.square_name(square), chess.piece_name(piece.piece_type))
                )

    return hanging


def detect_own_piece_hanging(board: chess.Board, move: chess.Move) -> list[tuple[str, str]]:
    """Detect if a move leaves the player's own pieces hanging.

    This detects blunders where the player left their own piece undefended.

    Args:
        board: Board state before the move
        move: The move the player made

    Returns:
        List of (square_name, piece_name) for player's pieces left hanging.
    """
    test_board = board.copy()
    test_board.push(move)

    hanging = []
    # After the move, it's opponent's turn
    opponent_color = test_board.turn
    player_color = not opponent_color

    for square in chess.SQUARES:
        piece = test_board.piece_at(square)
        if piece is None or piece.color != player_color:
            continue

        # Skip pawns and king
        if piece.piece_type in (chess.PAWN, chess.KING):
            continue

        # Check if the piece is attacked by opponent
        if test_board.is_attacked_by(opponent_color, square):
            # Check if it's defended by player
            if not test_board.is_attacked_by(player_color, square):
                hanging.append(
                    (chess.square_name(square), chess.piece_name(piece.piece_type))
                )

    return hanging


def classify_tactical_pattern(
    position: Position,
    board: chess.Board,
) -> tuple[PatternCategory | None, TacticalMotif | None]:
    """Classify the tactical pattern of a mistake.

    Detects both:
    - Missed opportunities (fork, pin, skewer, mate, opponent's hanging piece)
    - Blunders (leaving own piece hanging)

    Args:
        position: The analyzed position with best move info
        board: The board state before the move was played

    Returns:
        Tuple of (pattern category, tactical motif) or (None, None) if no pattern detected
    """
    if not position.best_move_uci or not position.move_uci:
        return None, None

    try:
        best_move = chess.Move.from_uci(position.best_move_uci)
        played_move = chess.Move.from_uci(position.move_uci)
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

    # Check for opponent's hanging pieces (missed capture opportunity)
    opponent_hanging = detect_opponent_hanging_piece(board)
    if opponent_hanging:
        return PatternCategory.MISSED_HANGING_PIECE, TacticalMotif(
            type="missed_hanging",
            attacking_piece=None,
            attacking_square=None,
            target_squares=[h[0] for h in opponent_hanging],
            target_pieces=[h[1] for h in opponent_hanging],
        )

    # Check if the played move left own pieces hanging
    own_hanging = detect_own_piece_hanging(board, played_move)
    if own_hanging:
        return PatternCategory.LEFT_PIECE_HANGING, TacticalMotif(
            type="left_hanging",
            attacking_piece=None,
            attacking_square=None,
            target_squares=[h[0] for h in own_hanging],
            target_pieces=[h[1] for h in own_hanging],
        )

    # Generic tactical miss
    if position.eval_drop and position.eval_drop >= 200:
        return PatternCategory.MISSED_TACTIC, None

    return None, None
