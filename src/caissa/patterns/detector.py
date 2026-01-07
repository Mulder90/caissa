"""Main pattern detection coordinator."""

from dataclasses import asdict

import chess

from caissa.core.models import (
    Game,
    Mistake,
    MoveQuality,
    Pattern,
    PatternCategory,
    Position,
)
from caissa.patterns.tactical import classify_tactical_pattern
from caissa.patterns.time_trouble import (
    classify_time_pattern,
    get_time_context,
    is_time_trouble,
)


class PatternDetector:
    """Detects weakness patterns from analyzed positions."""

    def detect_mistakes(
        self,
        game: Game,
        positions: list[Position],
    ) -> list[Mistake]:
        """Detect all mistakes and their patterns in a game.

        Args:
            game: The game being analyzed
            positions: Analyzed positions from the game

        Returns:
            List of detected mistakes with pattern classifications
        """
        mistakes: list[Mistake] = []

        for position in positions:
            # Only analyze player's bad moves
            if not position.is_player_move:
                continue

            if position.move_quality not in (
                MoveQuality.INACCURACY,
                MoveQuality.MISTAKE,
                MoveQuality.BLUNDER,
            ):
                continue

            if position.id is None:
                continue

            # Detect the pattern
            mistake = self._classify_mistake(game, position)
            if mistake:
                mistakes.append(mistake)

        return mistakes

    def _classify_mistake(self, game: Game, position: Position) -> Mistake | None:
        """Classify a single mistake position.

        Determines the pattern category and builds rich context.
        """
        if position.id is None or position.eval_drop is None:
            return None

        # Build the board state
        try:
            board = chess.Board(position.fen)
        except ValueError:
            return None

        # Check time patterns (record as flag, not primary category)
        # Pass time control info for relative threshold calculation
        time_pattern = classify_time_pattern(
            position, game.time_control, game.time_control_category
        )
        time_trouble = is_time_trouble(
            position, game.time_control, game.time_control_category
        )

        # Check tactical patterns
        tactical_pattern, tactical_motif = classify_tactical_pattern(position, board)

        # Determine primary category
        # Prioritize: tactical > time > phase-based
        # Tactical patterns (missed fork, missed mate) are more specific than time patterns
        if tactical_pattern:
            category = tactical_pattern
        elif time_pattern:
            category = time_pattern
        else:
            # Fall back to phase-based error
            category = self._phase_to_pattern(position)

        # Build context for LLM
        context = self._build_context(game, position, tactical_motif, time_trouble)

        return Mistake(
            id=None,
            position_id=position.id,
            game_id=game.id,
            category=category,
            subcategory=tactical_motif.type if tactical_motif else None,
            severity=position.move_quality or MoveQuality.MISTAKE,
            centipawn_loss=abs(position.eval_drop),
            is_time_trouble=time_trouble,
            context=context,
        )

    def _phase_to_pattern(self, position: Position) -> PatternCategory:
        """Map game phase to a pattern category."""
        from caissa.core.models import Phase

        phase_map = {
            Phase.OPENING: PatternCategory.OPENING_ERROR,
            Phase.MIDDLEGAME: PatternCategory.MIDDLEGAME_ERROR,
            Phase.ENDGAME: PatternCategory.ENDGAME_ERROR,
        }
        return phase_map.get(position.phase, PatternCategory.MIDDLEGAME_ERROR)

    def _build_context(
        self,
        game: Game,
        position: Position,
        tactical_motif,
        time_trouble: bool,
    ) -> dict:
        """Build rich context dictionary for LLM prompts."""
        context = {
            # Game info
            "game_id": game.id,
            "lichess_url": game.lichess_url,
            "player_color": game.player_color,
            "opponent": game.opponent_username,
            "player_rating": game.player_rating,
            "opponent_rating": game.opponent_rating,
            "time_control": game.time_control,
            "opening": game.opening_name,
            "result": game.player_result.value,
            # Position info
            "ply": position.ply,
            "move_number": (position.ply + 1) // 2,
            "fen": position.fen,
            "phase": position.phase.value,
            # Move info
            "played_move": position.move_san,
            "best_move": position.best_move_san,
            "eval_before": position.eval_before,
            "eval_after": position.eval_after,
            "eval_drop": position.eval_drop,
            "move_quality": position.move_quality.value if position.move_quality else None,
        }

        # Add time context
        time_ctx = get_time_context(position)
        context.update(time_ctx)

        # Add tactical motif if present
        if tactical_motif:
            context["tactic"] = asdict(tactical_motif)

        return context

    def aggregate_patterns(
        self,
        username: str,
        mistakes: list[Mistake],
        max_examples: int = 5,
    ) -> list[Pattern]:
        """Aggregate mistakes into patterns for a player.

        Args:
            username: Player username
            mistakes: All mistakes to aggregate
            max_examples: Maximum example positions to store per pattern

        Returns:
            List of aggregated patterns
        """
        # Group by category
        category_mistakes: dict[PatternCategory, list[Mistake]] = {}
        for mistake in mistakes:
            if mistake.category not in category_mistakes:
                category_mistakes[mistake.category] = []
            category_mistakes[mistake.category].append(mistake)

        patterns = []
        for category, cat_mistakes in category_mistakes.items():
            total_loss = sum(m.centipawn_loss for m in cat_mistakes)
            count = len(cat_mistakes)

            # Get best examples (highest centipawn loss)
            sorted_mistakes = sorted(cat_mistakes, key=lambda m: m.centipawn_loss, reverse=True)
            example_ids = [m.position_id for m in sorted_mistakes[:max_examples]]

            pattern = Pattern(
                id=None,
                player_username=username,
                pattern_type=category,
                occurrence_count=count,
                total_centipawn_loss=total_loss,
                avg_centipawn_loss=total_loss / count if count > 0 else 0,
                example_position_ids=example_ids,
            )
            patterns.append(pattern)

        # Sort by impact (occurrences * avg loss)
        patterns.sort(key=lambda p: p.occurrence_count * p.avg_centipawn_loss, reverse=True)

        return patterns


def detect_patterns_for_game(game: Game, positions: list[Position]) -> list[Mistake]:
    """Convenience function to detect patterns for a single game.

    Args:
        game: The game to analyze
        positions: Analyzed positions from the game

    Returns:
        List of detected mistakes
    """
    detector = PatternDetector()
    return detector.detect_mistakes(game, positions)


def aggregate_player_patterns(
    username: str,
    all_mistakes: list[Mistake],
) -> list[Pattern]:
    """Convenience function to aggregate patterns for a player.

    Args:
        username: Player username
        all_mistakes: All mistakes across games

    Returns:
        List of aggregated patterns
    """
    detector = PatternDetector()
    return detector.aggregate_patterns(username, all_mistakes)
