"""Data access layer for Caissa."""

import json
from datetime import datetime
from typing import Any

from caissa.core.models import (
    Game,
    GameResult,
    Mistake,
    MoveQuality,
    Pattern,
    PatternCategory,
    Phase,
    Position,
    TimeControlCategory,
)
from caissa.persistence.database import Database, get_database


class GameRepository:
    """Repository for game operations."""

    def __init__(self, db: Database | None = None):
        self.db = db or get_database()

    def save(self, game: Game) -> None:
        """Save or update a game."""
        with self.db.cursor() as cursor:
            cursor.execute(
                """
                INSERT OR REPLACE INTO games (
                    id, lichess_url, player_username, player_color,
                    opponent_username, opponent_rating, player_rating,
                    result, player_result, time_control, time_control_category,
                    opening_eco, opening_name, played_at, pgn, fetched_at, analyzed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    game.id,
                    game.lichess_url,
                    game.player_username,
                    game.player_color,
                    game.opponent_username,
                    game.opponent_rating,
                    game.player_rating,
                    game.result,
                    game.player_result.value,
                    game.time_control,
                    game.time_control_category.value,
                    game.opening_eco,
                    game.opening_name,
                    game.played_at,
                    game.pgn,
                    game.fetched_at,
                    game.analyzed_at,
                ),
            )

    def get_by_id(self, game_id: str) -> Game | None:
        """Get a game by ID."""
        with self.db.cursor() as cursor:
            cursor.execute("SELECT * FROM games WHERE id = ?", (game_id,))
            row = cursor.fetchone()
            if row is None:
                return None
            return self._row_to_game(row)

    def get_all(
        self,
        username: str | None = None,
        time_control: str | None = None,
        analyzed_only: bool = False,
        unanalyzed_only: bool = False,
        limit: int | None = None,
    ) -> list[Game]:
        """Get games with optional filters."""
        query = "SELECT * FROM games WHERE 1=1"
        params: list[Any] = []

        if username:
            query += " AND player_username = ?"
            params.append(username)

        if time_control:
            query += " AND time_control_category = ?"
            params.append(time_control)

        if analyzed_only:
            query += " AND analyzed_at IS NOT NULL"

        if unanalyzed_only:
            query += " AND analyzed_at IS NULL"

        query += " ORDER BY played_at DESC"

        if limit:
            query += " LIMIT ?"
            params.append(limit)

        with self.db.cursor() as cursor:
            cursor.execute(query, params)
            return [self._row_to_game(row) for row in cursor.fetchall()]

    def exists(self, game_id: str) -> bool:
        """Check if a game exists."""
        with self.db.cursor() as cursor:
            cursor.execute("SELECT 1 FROM games WHERE id = ?", (game_id,))
            return cursor.fetchone() is not None

    def mark_analyzed(self, game_id: str) -> None:
        """Mark a game as analyzed."""
        with self.db.cursor() as cursor:
            cursor.execute(
                "UPDATE games SET analyzed_at = ? WHERE id = ?",
                (datetime.now(), game_id),
            )

    def count(self, username: str | None = None) -> int:
        """Count games."""
        query = "SELECT COUNT(*) FROM games"
        params: list[Any] = []

        if username:
            query += " WHERE player_username = ?"
            params.append(username)

        with self.db.cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchone()[0]

    def _row_to_game(self, row: Any) -> Game:
        """Convert a database row to a Game object."""
        return Game(
            id=row["id"],
            lichess_url=row["lichess_url"],
            player_username=row["player_username"],
            player_color=row["player_color"],
            opponent_username=row["opponent_username"],
            opponent_rating=row["opponent_rating"],
            player_rating=row["player_rating"],
            result=row["result"],
            player_result=GameResult(row["player_result"]),
            time_control=row["time_control"],
            time_control_category=TimeControlCategory(row["time_control_category"]),
            opening_eco=row["opening_eco"],
            opening_name=row["opening_name"],
            played_at=row["played_at"],
            pgn=row["pgn"],
            fetched_at=row["fetched_at"],
            analyzed_at=row["analyzed_at"],
        )


class PositionRepository:
    """Repository for position operations."""

    def __init__(self, db: Database | None = None):
        self.db = db or get_database()

    def save_batch(self, positions: list[Position]) -> list[int]:
        """Save multiple positions and return their IDs."""
        ids = []
        with self.db.cursor() as cursor:
            for pos in positions:
                cursor.execute(
                    """
                    INSERT OR REPLACE INTO positions (
                        game_id, ply, fen, move_san, move_uci, is_player_move,
                        phase, clock_seconds, time_spent, eval_before, eval_after,
                        eval_drop, best_move_san, best_move_uci, move_quality
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        pos.game_id,
                        pos.ply,
                        pos.fen,
                        pos.move_san,
                        pos.move_uci,
                        pos.is_player_move,
                        pos.phase.value,
                        pos.clock_seconds,
                        pos.time_spent,
                        pos.eval_before,
                        pos.eval_after,
                        pos.eval_drop,
                        pos.best_move_san,
                        pos.best_move_uci,
                        pos.move_quality.value if pos.move_quality else None,
                    ),
                )
                ids.append(cursor.lastrowid)
        return ids

    def get_by_game(self, game_id: str) -> list[Position]:
        """Get all positions for a game."""
        with self.db.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM positions WHERE game_id = ? ORDER BY ply",
                (game_id,),
            )
            return [self._row_to_position(row) for row in cursor.fetchall()]

    def get_by_id(self, position_id: int) -> Position | None:
        """Get a position by ID."""
        with self.db.cursor() as cursor:
            cursor.execute("SELECT * FROM positions WHERE id = ?", (position_id,))
            row = cursor.fetchone()
            if row is None:
                return None
            return self._row_to_position(row)

    def delete_by_game(self, game_id: str) -> None:
        """Delete all positions for a game."""
        with self.db.cursor() as cursor:
            cursor.execute("DELETE FROM positions WHERE game_id = ?", (game_id,))

    def _row_to_position(self, row: Any) -> Position:
        """Convert a database row to a Position object."""
        return Position(
            id=row["id"],
            game_id=row["game_id"],
            ply=row["ply"],
            fen=row["fen"],
            move_san=row["move_san"],
            move_uci=row["move_uci"],
            is_player_move=bool(row["is_player_move"]),
            phase=Phase(row["phase"]),
            clock_seconds=row["clock_seconds"],
            time_spent=row["time_spent"],
            eval_before=row["eval_before"],
            eval_after=row["eval_after"],
            eval_drop=row["eval_drop"],
            best_move_san=row["best_move_san"],
            best_move_uci=row["best_move_uci"],
            move_quality=MoveQuality(row["move_quality"]) if row["move_quality"] else None,
        )


class MistakeRepository:
    """Repository for mistake operations."""

    def __init__(self, db: Database | None = None):
        self.db = db or get_database()

    def save(self, mistake: Mistake) -> int:
        """Save a mistake and return its ID."""
        with self.db.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO mistakes (
                    position_id, game_id, category, subcategory,
                    severity, centipawn_loss, is_time_trouble, context_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mistake.position_id,
                    mistake.game_id,
                    mistake.category.value,
                    mistake.subcategory,
                    mistake.severity.value,
                    mistake.centipawn_loss,
                    mistake.is_time_trouble,
                    json.dumps(mistake.context),
                ),
            )
            return cursor.lastrowid

    def save_batch(self, mistakes: list[Mistake]) -> list[int]:
        """Save multiple mistakes."""
        return [self.save(m) for m in mistakes]

    def get_by_game(self, game_id: str) -> list[Mistake]:
        """Get all mistakes for a game."""
        with self.db.cursor() as cursor:
            cursor.execute(
                "SELECT * FROM mistakes WHERE game_id = ? ORDER BY id",
                (game_id,),
            )
            return [self._row_to_mistake(row) for row in cursor.fetchall()]

    def get_by_category(
        self,
        category: PatternCategory,
        username: str | None = None,
        limit: int | None = None,
    ) -> list[Mistake]:
        """Get mistakes by category."""
        query = """
            SELECT m.* FROM mistakes m
            JOIN games g ON m.game_id = g.id
            WHERE m.category = ?
        """
        params: list[Any] = [category.value]

        if username:
            query += " AND g.player_username = ?"
            params.append(username)

        query += " ORDER BY m.centipawn_loss DESC"

        if limit:
            query += " LIMIT ?"
            params.append(limit)

        with self.db.cursor() as cursor:
            cursor.execute(query, params)
            return [self._row_to_mistake(row) for row in cursor.fetchall()]

    def delete_by_game(self, game_id: str) -> None:
        """Delete all mistakes for a game."""
        with self.db.cursor() as cursor:
            cursor.execute("DELETE FROM mistakes WHERE game_id = ?", (game_id,))

    def _row_to_mistake(self, row: Any) -> Mistake:
        """Convert a database row to a Mistake object."""
        return Mistake(
            id=row["id"],
            position_id=row["position_id"],
            game_id=row["game_id"],
            category=PatternCategory(row["category"]),
            subcategory=row["subcategory"],
            severity=MoveQuality(row["severity"]),
            centipawn_loss=row["centipawn_loss"],
            is_time_trouble=bool(row["is_time_trouble"]),
            context=json.loads(row["context_json"]) if row["context_json"] else {},
        )


class PatternRepository:
    """Repository for pattern operations."""

    def __init__(self, db: Database | None = None):
        self.db = db or get_database()

    def upsert(self, pattern: Pattern) -> int:
        """Insert or update a pattern."""
        with self.db.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO patterns (
                    player_username, pattern_type, occurrence_count,
                    total_centipawn_loss, avg_centipawn_loss, example_position_ids
                ) VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(player_username, pattern_type) DO UPDATE SET
                    occurrence_count = excluded.occurrence_count,
                    total_centipawn_loss = excluded.total_centipawn_loss,
                    avg_centipawn_loss = excluded.avg_centipawn_loss,
                    example_position_ids = excluded.example_position_ids,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    pattern.player_username,
                    pattern.pattern_type.value,
                    pattern.occurrence_count,
                    pattern.total_centipawn_loss,
                    pattern.avg_centipawn_loss,
                    json.dumps(pattern.example_position_ids),
                ),
            )
            return cursor.lastrowid

    def get_by_player(
        self,
        username: str,
        min_occurrences: int = 1,
    ) -> list[Pattern]:
        """Get all patterns for a player."""
        with self.db.cursor() as cursor:
            cursor.execute(
                """
                SELECT * FROM patterns
                WHERE player_username = ? AND occurrence_count >= ?
                ORDER BY occurrence_count DESC, avg_centipawn_loss DESC
                """,
                (username, min_occurrences),
            )
            return [self._row_to_pattern(row) for row in cursor.fetchall()]

    def get_top_patterns(
        self,
        username: str,
        limit: int = 10,
    ) -> list[Pattern]:
        """Get top patterns by occurrence and impact."""
        with self.db.cursor() as cursor:
            cursor.execute(
                """
                SELECT * FROM patterns
                WHERE player_username = ?
                ORDER BY (occurrence_count * avg_centipawn_loss) DESC
                LIMIT ?
                """,
                (username, limit),
            )
            return [self._row_to_pattern(row) for row in cursor.fetchall()]

    def delete_by_player(self, username: str) -> None:
        """Delete all patterns for a player."""
        with self.db.cursor() as cursor:
            cursor.execute(
                "DELETE FROM patterns WHERE player_username = ?",
                (username,),
            )

    def _row_to_pattern(self, row: Any) -> Pattern:
        """Convert a database row to a Pattern object."""
        return Pattern(
            id=row["id"],
            player_username=row["player_username"],
            pattern_type=PatternCategory(row["pattern_type"]),
            occurrence_count=row["occurrence_count"],
            total_centipawn_loss=row["total_centipawn_loss"],
            avg_centipawn_loss=row["avg_centipawn_loss"],
            example_position_ids=json.loads(row["example_position_ids"])
            if row["example_position_ids"]
            else [],
        )
