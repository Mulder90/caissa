"""Data models for Caissa."""

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class TimeControlCategory(str, Enum):
    """Time control categories."""

    BULLET = "bullet"
    BLITZ = "blitz"
    RAPID = "rapid"
    CLASSICAL = "classical"
    CORRESPONDENCE = "correspondence"


class GameResult(str, Enum):
    """Game result from player's perspective."""

    WIN = "win"
    LOSS = "loss"
    DRAW = "draw"


class Phase(str, Enum):
    """Game phase."""

    OPENING = "opening"
    MIDDLEGAME = "middlegame"
    ENDGAME = "endgame"


class MoveQuality(str, Enum):
    """Move quality classification."""

    BEST = "best"
    GOOD = "good"
    INACCURACY = "inaccuracy"
    MISTAKE = "mistake"
    BLUNDER = "blunder"


class PatternCategory(str, Enum):
    """Weakness pattern categories."""

    # Tactical - missed opportunities
    MISSED_FORK = "missed_fork"
    MISSED_PIN = "missed_pin"
    MISSED_SKEWER = "missed_skewer"
    MISSED_MATE = "missed_mate"
    MISSED_HANGING_PIECE = "missed_hanging_piece"  # Opponent had hanging piece
    MISSED_TACTIC = "missed_tactic"

    # Tactical - left piece vulnerable
    LEFT_PIECE_HANGING = "left_piece_hanging"  # Player left own piece undefended

    # Time trouble
    TIME_TROUBLE_BLUNDER = "time_trouble_blunder"
    PREMATURE_MOVE = "premature_move"

    # Positional by phase
    OPENING_ERROR = "opening_error"
    MIDDLEGAME_ERROR = "middlegame_error"
    ENDGAME_ERROR = "endgame_error"


@dataclass
class Game:
    """A chess game from Lichess."""

    id: str
    lichess_url: str
    player_username: str
    player_color: str  # 'white' or 'black'
    opponent_username: str | None
    opponent_rating: int | None
    player_rating: int | None
    result: str  # '1-0', '0-1', '1/2-1/2'
    player_result: GameResult
    time_control: str
    time_control_category: TimeControlCategory
    opening_eco: str | None
    opening_name: str | None
    played_at: datetime
    pgn: str
    fetched_at: datetime = field(default_factory=datetime.now)
    analyzed_at: datetime | None = None


@dataclass
class Position:
    """A position within a game."""

    id: int | None
    game_id: str
    ply: int
    fen: str
    move_san: str | None
    move_uci: str | None
    is_player_move: bool
    phase: Phase
    clock_seconds: int | None
    time_spent: int | None
    eval_before: float | None
    eval_after: float | None
    eval_drop: float | None
    best_move_san: str | None
    best_move_uci: str | None
    move_quality: MoveQuality | None


@dataclass
class Mistake:
    """A detected mistake with context."""

    id: int | None
    position_id: int
    game_id: str
    category: PatternCategory
    subcategory: str | None
    severity: MoveQuality  # inaccuracy, mistake, or blunder
    centipawn_loss: float
    is_time_trouble: bool
    context: dict[str, Any] = field(default_factory=dict)


@dataclass
class Pattern:
    """Aggregated weakness pattern."""

    id: int | None
    player_username: str
    pattern_type: PatternCategory
    occurrence_count: int
    total_centipawn_loss: float
    avg_centipawn_loss: float
    example_position_ids: list[int] = field(default_factory=list)


@dataclass
class ParsedPosition:
    """Intermediate representation during PGN parsing."""

    ply: int
    fen: str
    move_san: str | None
    move_uci: str | None
    is_player_move: bool
    clock_seconds: int | None
    time_spent: int | None
    eval_from_pgn: float | None  # Lichess eval embedded in PGN


@dataclass
class EngineEvaluation:
    """Stockfish evaluation result."""

    eval_cp: int  # Centipawns (positive = white advantage)
    eval_mate: int | None  # Mate in N (positive = white winning)
    best_move_uci: str
    best_move_san: str | None = None
    pv: list[str] = field(default_factory=list)  # Principal variation
    depth: int = 0


@dataclass
class TacticalMotif:
    """Detected tactical motif."""

    type: str  # 'fork', 'pin', 'skewer', 'mate', etc.
    attacking_piece: str | None
    attacking_square: str | None
    target_squares: list[str] = field(default_factory=list)
    target_pieces: list[str] = field(default_factory=list)
