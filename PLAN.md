# Caissa - Chess Weakness Analyzer

## Overview

A CLI/TUI tool that analyzes your Lichess games to identify recurring weakness patterns (blunders, missed tactics, time trouble errors) and generates structured context for LLM-based coaching explanations.

## Key Decisions

- **Python 3.13+** with modern type hints
- **MVP first** - core pipeline, then TUI
- **Stockfish required** - for accurate evaluation
- **Opening book auto-download** - `caissa init` fetches gm2600.bin
- **LLM abstracted** - output structured prompts/JSON, wire up LLM later
- **SQLite persistence** - track games, analysis, patterns over time
- **Hybrid CLI/TUI** - commands + interactive mode

---

## Architecture

```
┌──────────────┐    ┌──────────────┐    ┌─────────────────┐    ┌─────────────┐    ┌─────────────┐
│  INGESTION   │───►│  EXTRACTION  │───►│CONTEXTUALIZATION│───►│  PATTERNS   │───►│  SYNTHESIS  │
│              │    │              │    │                 │    │             │    │             │
│ Lichess API  │    │ python-chess │    │   Stockfish     │    │  Detector   │    │ LLM Prompts │
│ PGN + clocks │    │ Phase detect │    │   Book lookup   │    │  Classify   │    │ Structured  │
└──────────────┘    └──────────────┘    └─────────────────┘    └─────────────┘    └─────────────┘
```

---

## Implementation Status

### Phase 1: Foundation ✅ COMPLETE
- [x] `pyproject.toml` with dependencies
- [x] Project scaffolding (directories, `__init__.py` files)
- [x] Configuration management (`core/config.py`)
- [x] Data models (`core/models.py`)
- [x] SQLite schema and database setup (`persistence/database.py`, `repository.py`)
- [x] CLI skeleton (`cli/main.py`)
- [x] Config/init commands (`cli/config.py`)

**Test:** `caissa init` and `caissa config show` work

### Phase 2: Ingestion ✅ COMPLETE
- [x] Lichess API client (`ingestion/lichess.py`)
  - Streams NDJSON from Lichess API
  - Fetches with `clocks=true`, `evals=true`, `opening=true`
  - Supports time control filtering, date range
- [x] Fetch command (`cli/fetch.py`)
- [x] Games stored in SQLite with full PGN

**Test:** `caissa fetch games DrNykterstein --max 5` works

### Phase 3: Extraction ✅ COMPLETE
- [x] PGN parser (`extraction/parser.py`)
  - Extracts clock data from `[%clk H:MM:SS]`
  - Extracts eval from `[%eval 0.32]` or `[%eval #3]`
  - Calculates time spent per move
- [x] Phase detection (`extraction/phase.py`)
  - Opening/Middlegame/Endgame based on move number + material

**Test:** Parse game and verify clock/eval/phase extraction

### Phase 4: Analysis ✅ COMPLETE
- [x] Stockfish wrapper (`analysis/stockfish.py`)
- [x] Opening book lookup (`analysis/book.py`)
- [x] Position evaluator (`analysis/evaluator.py`)
- [x] Analyze command (`cli/analyze.py`)

**Test:** `caissa analyze game <ID> --depth 10` works

### Phase 5: Pattern Detection ✅ COMPLETE
- [x] Pattern categories (already in `core/models.py` as `PatternCategory` enum)
- [x] Tactical detector (`patterns/tactical.py`)
  - Fork detection (piece attacks 2+ valuable pieces)
  - Pin detection (piece creates absolute pin)
  - Skewer detection (reverse pin)
  - Hanging piece detection
  - Missed mate detection (from eval)
- [x] Time trouble detector (`patterns/time_trouble.py`)
  - Time trouble blunders (clock < 30s)
  - Premature moves (< 3s + blunder)
- [x] Main detector (`patterns/detector.py`)
  - Classifies mistakes by pattern type
  - Builds rich context for LLM prompts
  - Aggregates patterns across games
- [x] CLI integration (`cli/analyze.py`)
  - `caissa analyze` now detects patterns automatically
  - `caissa analyze patterns` for re-running pattern detection

**Test:** `caissa analyze patterns` shows detected weakness patterns

### Phase 6: Reporting ✅ PARTIAL
- [x] Report commands (`cli/report.py`)
  - `caissa report summary` - pattern summary with impact scores
  - `caissa report game <ID>` - detailed single game report
  - Rich terminal output with tables and formatting
  - JSON export for both commands
- [ ] LLM prompt builder (`synthesis/prompts.py`) - pending

**Test:** `caissa report summary` and `caissa report game <ID>` work

### Phase 7: TUI ⏳ POST-MVP
- [ ] Textual app
- [ ] Chess board widget
- [ ] Game browser

---

## Project Structure

```
caissa/
├── pyproject.toml
├── README.md
├── PLAN.md
├── .gitignore
├── src/caissa/
│   ├── __init__.py
│   ├── __main__.py
│   ├── cli/
│   │   ├── __init__.py
│   │   ├── main.py          # Typer app, entry point
│   │   ├── fetch.py         # caissa fetch commands
│   │   ├── analyze.py       # caissa analyze commands
│   │   ├── report.py        # caissa report commands
│   │   └── config.py        # caissa config/init commands
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py        # Pydantic settings
│   │   └── models.py        # Data models
│   ├── ingestion/
│   │   ├── __init__.py
│   │   └── lichess.py       # Lichess API client
│   ├── extraction/
│   │   ├── __init__.py
│   │   ├── parser.py        # PGN parsing
│   │   └── phase.py         # Phase detection
│   ├── analysis/
│   │   ├── __init__.py
│   │   ├── stockfish.py     # Stockfish wrapper
│   │   ├── book.py          # Polyglot book lookup
│   │   └── evaluator.py     # Position evaluation
│   ├── patterns/
│   │   ├── __init__.py
│   │   ├── detector.py      # Main pattern detector
│   │   ├── tactical.py      # Fork, pin, skewer, mate detection
│   │   └── time_trouble.py  # Clock-correlated errors
│   ├── synthesis/
│   │   ├── __init__.py
│   │   └── prompts.py       # LLM prompt generation
│   └── persistence/
│       ├── __init__.py
│       ├── database.py      # SQLite management
│       └── repository.py    # Data access layer
├── docs/
│   └── architecture.md      # Architecture documentation
└── tests/

# User data stored in ~/.local/share/caissa/
#   ├── caissa.db            # SQLite database
#   └── books/gm2600.bin     # Opening book (auto-downloaded)
```

---

## CLI Commands

```bash
# Setup
caissa init                              # Initialize: download book, init DB, configure
caissa config show                       # Show configuration
caissa config set <key> <value>          # Set config value

# Fetch games
caissa fetch games [USERNAME]            # Fetch games from Lichess
  --since DATE                           # Games after date (YYYY-MM-DD)
  --max N                                # Max games to fetch (default: 100)
  --time-control TC                      # bullet|blitz|rapid|classical|all
  --rated/--all-games                    # Rated only (default) or all
caissa fetch game <GAME_ID>              # Fetch single game by ID

# Analysis
caissa analyze                           # Analyze fetched games with Stockfish
  --depth N                              # Stockfish depth (default: 18)
  --force                                # Re-analyze already analyzed games
  --max N                                # Max games to analyze
  --username USER                        # Analyze specific user's games
caissa analyze game <GAME_ID>            # Analyze a single game
  --depth N                              # Stockfish depth
caissa analyze patterns                  # Re-run pattern detection only (no Stockfish)
  --username USER                        # For specific user

# Reports
caissa report summary                    # Pattern summary across all games
  --top N                                # Show top N patterns (default: 10)
  --format rich|json                     # Output format
  --username USER                        # For specific user
caissa report game <GAME_ID>             # Detailed single game report
  --format rich|json                     # Output format
  --all                                  # Show all moves, not just mistakes
caissa report prompt <PATTERN>           # Generate LLM prompt (coming soon)
  --output FILE                          # Write to file instead of stdout
```

---

## Database Schema

```sql
CREATE TABLE games (
    id TEXT PRIMARY KEY,              -- Lichess game ID
    lichess_url TEXT NOT NULL,
    player_username TEXT NOT NULL,
    player_color TEXT NOT NULL,       -- 'white'/'black'
    opponent_username TEXT,
    opponent_rating INTEGER,
    player_rating INTEGER,
    result TEXT NOT NULL,             -- '1-0', '0-1', '1/2-1/2'
    player_result TEXT NOT NULL,      -- 'win', 'loss', 'draw'
    time_control TEXT NOT NULL,
    time_control_category TEXT,       -- 'bullet'/'blitz'/'rapid'/'classical'
    opening_eco TEXT,
    opening_name TEXT,
    played_at TIMESTAMP,
    pgn TEXT NOT NULL,
    fetched_at TIMESTAMP,
    analyzed_at TIMESTAMP
);

CREATE TABLE positions (
    id INTEGER PRIMARY KEY,
    game_id TEXT REFERENCES games(id),
    ply INTEGER,
    fen TEXT,
    move_san TEXT,
    move_uci TEXT,
    is_player_move BOOLEAN,
    phase TEXT,                       -- 'opening'/'middlegame'/'endgame'
    clock_seconds INTEGER,
    time_spent INTEGER,
    eval_before REAL,
    eval_after REAL,
    eval_drop REAL,
    best_move_san TEXT,
    best_move_uci TEXT,
    move_quality TEXT                 -- 'best'/'good'/'inaccuracy'/'mistake'/'blunder'
);

CREATE TABLE mistakes (
    id INTEGER PRIMARY KEY,
    position_id INTEGER REFERENCES positions(id),
    game_id TEXT REFERENCES games(id),
    category TEXT,                    -- 'missed_fork', 'time_trouble_blunder', etc.
    subcategory TEXT,
    severity TEXT,
    centipawn_loss REAL,
    is_time_trouble BOOLEAN,
    context_json TEXT                 -- Rich context for LLM
);

CREATE TABLE patterns (
    id INTEGER PRIMARY KEY,
    player_username TEXT,
    pattern_type TEXT,
    occurrence_count INTEGER,
    total_centipawn_loss REAL,
    avg_centipawn_loss REAL,
    example_position_ids TEXT         -- JSON array
);
```

---

## Pattern Categories

### Tactical (detected from best move analysis)
- `missed_tactic` - Generic tactical miss with high centipawn loss
- `missed_mate` - Had winning checkmate but missed it (eval > 9000 cp)
- `missed_fork` - Best move attacks 2+ valuable pieces
- `missed_pin` - Best move creates absolute pin through king
- `missed_skewer` - Best move is a skewer (reverse pin)
- `hanging_piece` - Left a piece undefended and attackable

### Time Trouble (detected from clock data)
- `time_trouble_blunder` - Blunder with < 30s on clock
- `premature_move` - Moved too quickly (< 3s) and made an error

### Positional (fallback by phase)
- `opening_error` - Error in opening phase (no tactical pattern detected)
- `middlegame_error` - Error in middlegame phase
- `endgame_error` - Error in endgame phase

### Priority Order
Patterns are classified in this priority order:
1. **Tactical** - Most specific (missed_mate > missed_fork > missed_pin > etc.)
2. **Time trouble** - If no tactical pattern but time-related
3. **Phase-based** - Fallback when no other pattern detected

---

## Configuration

Location: `~/.config/caissa/config.toml`

```toml
[lichess]
username = ""
default_time_controls = ["blitz", "rapid"]
rated_only = true

[stockfish]
path = ""  # Auto-detected if empty
depth = 18
threads = 2

[analysis]
inaccuracy_threshold = 50   # centipawns
mistake_threshold = 100
blunder_threshold = 200
time_trouble_seconds = 30

[database]
path = "~/.local/share/caissa/caissa.db"

[books]
path = "~/.local/share/caissa/books/gm2600.bin"
```

---

## LLM Prompt Output Example

```json
{
  "pattern_type": "missed_fork",
  "occurrences": 7,
  "avg_centipawn_loss": 340,
  "examples": [
    {
      "fen": "r1bqkb1r/pppp1ppp/2n2n2/4p2Q/2B1P3/8/PPPP1PPP/RNB1K1NR w KQkq - 4 4",
      "played": "Qf3",
      "best": "Qxf7+",
      "eval_drop": 900,
      "phase": "opening",
      "tactic": {
        "type": "fork",
        "forking_piece": "queen",
        "targets": ["king", "rook"]
      }
    }
  ],
  "prompt": "You are a chess coach analyzing a player's recurring weakness..."
}
```
