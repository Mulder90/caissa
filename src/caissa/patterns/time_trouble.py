"""Time trouble pattern detection."""

from caissa.core.config import get_config
from caissa.core.models import MoveQuality, PatternCategory, Position


def is_time_trouble(position: Position, threshold_seconds: int | None = None) -> bool:
    """Check if a position was played in time trouble.

    Args:
        position: The position to check
        threshold_seconds: Custom threshold, or use config default

    Returns:
        True if the player was in time trouble (clock below threshold)
    """
    if position.clock_seconds is None:
        return False

    if threshold_seconds is None:
        config = get_config()
        threshold_seconds = config.analysis.time_trouble_seconds

    return position.clock_seconds < threshold_seconds


def is_premature_move(position: Position, min_think_seconds: int = 3) -> bool:
    """Check if a move was made too quickly to be well-considered.

    A premature move is one where the player spent very little time
    (less than min_think_seconds) but made a significant error.

    Args:
        position: The position to check
        min_think_seconds: Minimum expected thinking time

    Returns:
        True if the move was made prematurely
    """
    if position.time_spent is None:
        return False

    # Must be a bad move to be considered premature
    if position.move_quality not in (MoveQuality.MISTAKE, MoveQuality.BLUNDER):
        return False

    return position.time_spent < min_think_seconds


def classify_time_pattern(position: Position) -> PatternCategory | None:
    """Classify time-related patterns for a position.

    Args:
        position: The analyzed position

    Returns:
        PatternCategory if a time pattern is detected, None otherwise
    """
    # Must be a bad move
    if position.move_quality not in (
        MoveQuality.INACCURACY,
        MoveQuality.MISTAKE,
        MoveQuality.BLUNDER,
    ):
        return None

    # Check for premature move first (more specific)
    if is_premature_move(position):
        return PatternCategory.PREMATURE_MOVE

    # Check for time trouble blunder
    if is_time_trouble(position):
        if position.move_quality == MoveQuality.BLUNDER:
            return PatternCategory.TIME_TROUBLE_BLUNDER

    return None


def get_time_context(position: Position) -> dict:
    """Get time-related context for a position.

    Returns a dictionary with time information useful for LLM prompts.
    """
    context = {
        "clock_seconds": position.clock_seconds,
        "time_spent": position.time_spent,
        "in_time_trouble": is_time_trouble(position),
        "is_premature": is_premature_move(position),
    }

    # Add formatted time strings
    if position.clock_seconds is not None:
        minutes, seconds = divmod(position.clock_seconds, 60)
        context["clock_formatted"] = f"{minutes}:{seconds:02d}"

    if position.time_spent is not None:
        if position.time_spent >= 60:
            minutes, seconds = divmod(position.time_spent, 60)
            context["time_spent_formatted"] = f"{minutes}m {seconds}s"
        else:
            context["time_spent_formatted"] = f"{position.time_spent}s"

    return context
