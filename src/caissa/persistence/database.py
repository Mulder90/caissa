"""SQLite database management for Caissa."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from caissa.core.config import get_config

SCHEMA = """
-- Core game storage
CREATE TABLE IF NOT EXISTS games (
    id TEXT PRIMARY KEY,
    lichess_url TEXT NOT NULL,
    player_username TEXT NOT NULL,
    player_color TEXT NOT NULL,
    opponent_username TEXT,
    opponent_rating INTEGER,
    player_rating INTEGER,
    result TEXT NOT NULL,
    player_result TEXT NOT NULL,
    time_control TEXT NOT NULL,
    time_control_category TEXT,
    opening_eco TEXT,
    opening_name TEXT,
    played_at TIMESTAMP NOT NULL,
    pgn TEXT NOT NULL,
    fetched_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    analyzed_at TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_games_player ON games(player_username);
CREATE INDEX IF NOT EXISTS idx_games_time_control ON games(time_control_category);
CREATE INDEX IF NOT EXISTS idx_games_played_at ON games(played_at);

-- Individual positions within games
CREATE TABLE IF NOT EXISTS positions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    game_id TEXT NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    ply INTEGER NOT NULL,
    fen TEXT NOT NULL,
    move_san TEXT,
    move_uci TEXT,
    is_player_move BOOLEAN NOT NULL,
    phase TEXT NOT NULL,
    clock_seconds INTEGER,
    time_spent INTEGER,
    eval_before REAL,
    eval_after REAL,
    eval_drop REAL,
    best_move_san TEXT,
    best_move_uci TEXT,
    move_quality TEXT,
    UNIQUE(game_id, ply)
);

CREATE INDEX IF NOT EXISTS idx_positions_game ON positions(game_id);
CREATE INDEX IF NOT EXISTS idx_positions_quality ON positions(move_quality);

-- Detected mistakes
CREATE TABLE IF NOT EXISTS mistakes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    position_id INTEGER NOT NULL REFERENCES positions(id) ON DELETE CASCADE,
    game_id TEXT NOT NULL REFERENCES games(id) ON DELETE CASCADE,
    category TEXT NOT NULL,
    subcategory TEXT,
    severity TEXT NOT NULL,
    centipawn_loss REAL NOT NULL,
    is_time_trouble BOOLEAN DEFAULT FALSE,
    context_json TEXT
);

CREATE INDEX IF NOT EXISTS idx_mistakes_game ON mistakes(game_id);
CREATE INDEX IF NOT EXISTS idx_mistakes_category ON mistakes(category);

-- Aggregated patterns
CREATE TABLE IF NOT EXISTS patterns (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    player_username TEXT NOT NULL,
    pattern_type TEXT NOT NULL,
    occurrence_count INTEGER DEFAULT 0,
    total_centipawn_loss REAL DEFAULT 0,
    avg_centipawn_loss REAL,
    example_position_ids TEXT,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(player_username, pattern_type)
);

CREATE INDEX IF NOT EXISTS idx_patterns_player ON patterns(player_username);

-- Configuration storage
CREATE TABLE IF NOT EXISTS config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
"""


class Database:
    """SQLite database manager."""

    def __init__(self, db_path: str | Path | None = None):
        if db_path is None:
            db_path = get_config().database.path
        self.db_path = Path(db_path)
        self._connection: sqlite3.Connection | None = None

    def _get_connection(self) -> sqlite3.Connection:
        """Get or create database connection."""
        if self._connection is None:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self._connection = sqlite3.connect(
                self.db_path,
                detect_types=sqlite3.PARSE_DECLTYPES | sqlite3.PARSE_COLNAMES,
            )
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
        return self._connection

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Context manager for database connection."""
        conn = self._get_connection()
        try:
            yield conn
        finally:
            pass  # Keep connection open for reuse

    @contextmanager
    def cursor(self) -> Iterator[sqlite3.Cursor]:
        """Context manager for database cursor with auto-commit."""
        with self.connection() as conn:
            cursor = conn.cursor()
            try:
                yield cursor
                conn.commit()
            except Exception:
                conn.rollback()
                raise

    def init_schema(self) -> None:
        """Initialize the database schema."""
        with self.cursor() as cursor:
            cursor.executescript(SCHEMA)

    def close(self) -> None:
        """Close the database connection."""
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def get_stats(self) -> dict[str, int]:
        """Get database statistics."""
        with self.cursor() as cursor:
            stats = {}

            cursor.execute("SELECT COUNT(*) FROM games")
            stats["games"] = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM games WHERE analyzed_at IS NOT NULL")
            stats["analyzed_games"] = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM positions")
            stats["positions"] = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM mistakes")
            stats["mistakes"] = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM patterns")
            stats["patterns"] = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(DISTINCT player_username) FROM games")
            stats["players"] = cursor.fetchone()[0]

            return stats


# Global database instance
_db: Database | None = None


def get_database() -> Database:
    """Get the global database instance."""
    global _db
    if _db is None:
        _db = Database()
    return _db


def init_database() -> Database:
    """Initialize the database with schema."""
    db = get_database()
    db.init_schema()
    return db
