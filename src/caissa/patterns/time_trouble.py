"""Time trouble pattern detection."""

import re

from caissa.core.config import get_config
from caissa.core.models import MoveQuality, PatternCategory, Position, TimeControlCategory


def parse_time_control(time_control: str) -> tuple[int, int]:
    """Parse a time control string into initial seconds and increment.

    Args:
        time_control: Time control string like "180+0", "600+5", "1/2+0"

    Returns:
        Tuple of (initial_seconds, increment_seconds)
    """
    if not time_control:
        return 0, 0

    # Handle correspondence format like "1/2" (days)
    if "/" in time_control and "+" not in time_control:
        return 0, 0  # Correspondence, no meaningful time pressure

    # Parse formats like "180+0", "600+5", "180"
    match = re.match(r"(\d+)(?:\+(\d+))?", time_control)
    if match:
        initial = int(match.group(1))
        increment = int(match.group(2)) if match.group(2) else 0
        return initial, increment

    return 0, 0


def get_time_trouble_threshold(
    time_control: str | None = None,
    time_control_category: TimeControlCategory | None = None,
) -> int:
    """Calculate the time trouble threshold based on time control.

    Uses relative thresholds:
    - Bullet: <10 seconds (can't think much anyway)
    - Blitz: <15 seconds
    - Rapid: <30 seconds or <5% of initial time
    - Classical: <60 seconds or <5% of initial time

    Args:
        time_control: Time control string like "180+0"
        time_control_category: Category (bullet, blitz, etc.)

    Returns:
        Time trouble threshold in seconds
    """
    config = get_config()
    default_threshold = config.analysis.time_trouble_seconds

    if not time_control_category:
        return default_threshold

    # Category-based thresholds
    category_thresholds = {
        TimeControlCategory.BULLET: 10,
        TimeControlCategory.BLITZ: 15,
        TimeControlCategory.RAPID: 30,
        TimeControlCategory.CLASSICAL: 60,
        TimeControlCategory.CORRESPONDENCE: 0,  # No time trouble in correspondence
    }

    base_threshold = category_thresholds.get(time_control_category, default_threshold)

    # For rapid and classical, also consider 5% of initial time
    if time_control and time_control_category in (
        TimeControlCategory.RAPID,
        TimeControlCategory.CLASSICAL,
    ):
        initial_seconds, _ = parse_time_control(time_control)
        if initial_seconds > 0:
            percentage_threshold = int(initial_seconds * 0.05)
            base_threshold = max(base_threshold, percentage_threshold)

    return base_threshold


def is_time_trouble(
    position: Position,
    time_control: str | None = None,
    time_control_category: TimeControlCategory | None = None,
) -> bool:
    """Check if a position was played in time trouble.

    Args:
        position: The position to check
        time_control: Time control string for relative threshold calculation
        time_control_category: Category for threshold calculation

    Returns:
        True if the player was in time trouble (clock below threshold)
    """
    if position.clock_seconds is None:
        return False

    threshold = get_time_trouble_threshold(time_control, time_control_category)
    return position.clock_seconds < threshold


def get_premature_move_threshold(
    time_control: str | None = None,
    time_control_category: TimeControlCategory | None = None,
) -> int:
    """Get the minimum thinking time threshold based on time control.

    Faster time controls have lower thresholds for what counts as "premature".

    Args:
        time_control: Time control string
        time_control_category: Category

    Returns:
        Minimum expected thinking time in seconds
    """
    if not time_control_category:
        return 3  # Default

    # Adjust based on time control
    thresholds = {
        TimeControlCategory.BULLET: 1,  # 1 second is rushed in bullet
        TimeControlCategory.BLITZ: 2,   # 2 seconds in blitz
        TimeControlCategory.RAPID: 3,   # 3 seconds in rapid
        TimeControlCategory.CLASSICAL: 5,  # 5 seconds in classical
        TimeControlCategory.CORRESPONDENCE: 0,  # N/A
    }

    base = thresholds.get(time_control_category, 3)

    # If there's an increment, factor it in
    if time_control:
        _, increment = parse_time_control(time_control)
        if increment > 0:
            # With increment, using less than half the increment is premature
            base = max(base, increment // 2)

    return base


def is_premature_move(
    position: Position,
    time_control: str | None = None,
    time_control_category: TimeControlCategory | None = None,
) -> bool:
    """Check if a move was made too quickly to be well-considered.

    A premature move is one where the player spent very little time
    but made a significant error.

    Args:
        position: The position to check
        time_control: Time control string
        time_control_category: Category

    Returns:
        True if the move was made prematurely
    """
    if position.time_spent is None:
        return False

    # Must be a bad move to be considered premature
    if position.move_quality not in (MoveQuality.MISTAKE, MoveQuality.BLUNDER):
        return False

    threshold = get_premature_move_threshold(time_control, time_control_category)
    return position.time_spent < threshold


def classify_time_pattern(
    position: Position,
    time_control: str | None = None,
    time_control_category: TimeControlCategory | None = None,
) -> PatternCategory | None:
    """Classify time-related patterns for a position.

    Args:
        position: The analyzed position
        time_control: Time control string
        time_control_category: Category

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
    if is_premature_move(position, time_control, time_control_category):
        return PatternCategory.PREMATURE_MOVE

    # Check for time trouble blunder
    if is_time_trouble(position, time_control, time_control_category):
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
