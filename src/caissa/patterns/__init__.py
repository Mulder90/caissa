"""Patterns module - detect weakness patterns."""

from caissa.patterns.detector import (
    PatternDetector,
    aggregate_player_patterns,
    detect_patterns_for_game,
)
from caissa.patterns.tactical import classify_tactical_pattern
from caissa.patterns.time_trouble import classify_time_pattern, is_time_trouble

__all__ = [
    "PatternDetector",
    "detect_patterns_for_game",
    "aggregate_player_patterns",
    "classify_tactical_pattern",
    "classify_time_pattern",
    "is_time_trouble",
]
