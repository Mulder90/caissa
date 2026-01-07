# Caissa Architecture

## Overview

Caissa is a chess weakness analyzer that processes Lichess games through a multi-stage pipeline to identify recurring mistake patterns and generate coaching insights.

## Design Principles

1. **LLMs for explanation, not analysis** - Chess engines (Stockfish) handle position evaluation; LLMs synthesize human-readable coaching based on structured data
2. **Rich context for LLMs** - Each mistake includes FEN, moves, eval drops, clock data, tactical themes, and similar past occurrences
3. **Pattern-centric output** - Group mistakes by type (missed forks, time trouble blunders) rather than chronologically
4. **Incremental processing** - Fetch → Store → Analyze → Detect → Synthesize, with persistence at each stage

## Pipeline Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────────┐
│                                    CAISSA PIPELINE                                   │
└─────────────────────────────────────────────────────────────────────────────────────┘

     ┌──────────────┐
     │   LICHESS    │
     │     API      │
     └──────┬───────┘
            │ PGN + clocks + evals
            ▼
┌──────────────────────┐
│      INGESTION       │  ← ingestion/lichess.py
│                      │
│  • Stream NDJSON     │
│  • Parse game meta   │
│  • Store raw PGN     │
└──────────┬───────────┘
           │
           ▼
    ┌──────────────┐
    │    SQLite    │  games table
    │   DATABASE   │
    └──────┬───────┘
           │
           ▼
┌──────────────────────┐
│     EXTRACTION       │  ← extraction/parser.py, phase.py
│                      │
│  • Parse PGN moves   │
│  • Extract [%clk]    │
│  • Extract [%eval]   │
│  • Detect phase      │
│  • Calculate time    │
│    spent per move    │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│  CONTEXTUALIZATION   │  ← analysis/stockfish.py, book.py, evaluator.py
│                      │
│  • Stockfish eval    │
│  • Best move lookup  │
│  • Opening book      │
│    comparison        │
│  • Eval drop calc    │
│  • Move quality      │
│    classification    │
└──────────┬───────────┘
           │
           ▼
    ┌──────────────┐
    │    SQLite    │  positions table
    │   DATABASE   │
    └──────┬───────┘
           │
           ▼
┌──────────────────────┐
│   PATTERN DETECTION  │  ← patterns/detector.py, tactical.py, time_trouble.py
│                      │
│  • Tactical motifs   │
│    (fork, pin, etc)  │
│  • Time trouble      │
│    correlation       │
│  • Phase-specific    │
│    error patterns    │
│  • Aggregate across  │
│    games             │
└──────────┬───────────┘
           │
           ▼
    ┌──────────────┐
    │    SQLite    │  mistakes, patterns tables
    │   DATABASE   │
    └──────┬───────┘
           │
           ▼
┌──────────────────────┐
│      SYNTHESIS       │  ← synthesis/prompts.py
│                      │
│  • Build structured  │
│    JSON context      │
│  • Generate LLM      │
│    prompts           │
│  • Group by pattern  │
│    type              │
└──────────┬───────────┘
           │
           ▼
┌──────────────────────┐
│     LLM OUTPUT       │
│                      │
│  • JSON with FEN,    │
│    moves, context    │
│  • Prompt templates  │
│  • Ready for Claude/ │
│    GPT/local LLM     │
└──────────────────────┘
```

## Data Flow

### 1. Ingestion (Lichess API → SQLite)

```
Lichess API (NDJSON stream)
    │
    ├── Game metadata (id, players, ratings, time control)
    ├── Opening info (ECO, name)
    ├── Result
    └── PGN with annotations:
        • [%clk 0:05:32] - clock time remaining
        • [%eval 0.32] or [%eval #3] - position evaluation
    │
    ▼
games table
```

### 2. Extraction (PGN → Positions)

```
PGN string
    │
    ├── python-chess parses moves
    ├── Regex extracts clock/eval from comments
    ├── Phase detector classifies opening/middle/endgame
    └── Time spent calculated from clock deltas
    │
    ▼
List[ParsedPosition]
    • ply, fen, move_san, move_uci
    • is_player_move
    • clock_seconds, time_spent
    • eval_from_pgn
```

### 3. Contextualization (Positions → Evaluated Positions)

```
ParsedPosition + Stockfish + Opening Book
    │
    ├── Stockfish analyzes each position
    │   • eval_cp (centipawns)
    │   • best_move_uci, best_move_san
    │   • principal variation
    │
    ├── Opening book checks if move is theory
    │
    ├── Eval drop = eval_before - eval_after
    │
    └── Move quality classification:
        • best: played == engine best
        • good: eval_drop < 50cp
        • inaccuracy: 50cp <= eval_drop < 100cp
        • mistake: 100cp <= eval_drop < 200cp
        • blunder: eval_drop >= 200cp
    │
    ▼
positions table
```

### 4. Pattern Detection (Positions → Mistakes → Patterns)

```
Evaluated positions with mistakes/blunders
    │
    ├── Tactical detector:
    │   • Missed fork (best move attacks 2+ pieces)
    │   • Missed pin (best move creates pin)
    │   • Missed mate
    │   • Hanging piece
    │
    ├── Time trouble detector:
    │   • Clock < 30s + blunder = time_trouble_blunder
    │   • Move time < 3s + blunder = premature_move
    │
    └── Aggregate across games:
        • Count occurrences per pattern
        • Calculate avg centipawn loss
        • Store example positions
    │
    ▼
mistakes table + patterns table
```

### 5. Synthesis (Patterns → LLM Prompts)

```
Pattern with examples
    │
    ├── Structured JSON:
    │   {
    │     "pattern_type": "missed_fork",
    │     "occurrences": 7,
    │     "avg_centipawn_loss": 340,
    │     "examples": [
    │       {
    │         "fen": "...",
    │         "played": "Nf3",
    │         "best": "Nxe5",
    │         "eval_drop": 450,
    │         "phase": "middlegame",
    │         "clock": 25,
    │         "tactic": {"type": "fork", "targets": ["queen", "rook"]}
    │       }
    │     ]
    │   }
    │
    └── LLM prompt template:
        "You are a chess coach. Analyze this recurring weakness..."
    │
    ▼
Coaching explanation from LLM
```

## Module Structure

```
src/caissa/
│
├── cli/                    # Command-line interface
│   ├── main.py            # Typer app entry point
│   ├── config.py          # caissa init, caissa config show/set
│   ├── fetch.py           # caissa fetch games/game
│   ├── analyze.py         # caissa analyze, analyze game, analyze patterns
│   └── report.py          # caissa report summary/game
│
├── core/                   # Core types and config
│   ├── config.py          # Pydantic settings, TOML loading
│   └── models.py          # Data classes (Game, Position, Mistake, Pattern)
│
├── ingestion/              # Data ingestion
│   └── lichess.py         # Lichess API client, NDJSON streaming
│
├── extraction/             # PGN processing
│   ├── parser.py          # PGN parsing, clock/eval extraction
│   └── phase.py           # Opening/middlegame/endgame detection
│
├── analysis/               # Position analysis
│   ├── stockfish.py       # Stockfish UCI wrapper
│   ├── book.py            # Polyglot opening book lookup
│   └── evaluator.py       # Combines parsing + engine + book
│
├── patterns/               # Pattern detection
│   ├── detector.py        # Main pattern coordinator, aggregation
│   ├── tactical.py        # Fork, pin, skewer, mate, hanging piece detection
│   └── time_trouble.py    # Clock-correlated blunders, premature moves
│   # Note: PatternCategory enum is in core/models.py
│
├── synthesis/              # LLM output generation
│   └── prompts.py         # Structured JSON + prompt templates
│
└── persistence/            # Data storage
    ├── database.py        # SQLite connection, schema
    └── repository.py      # Data access layer (GameRepository, etc.)
```

## Database Schema

```
┌─────────────────────────────────────────────────────────────────┐
│                         DATABASE SCHEMA                          │
└─────────────────────────────────────────────────────────────────┘

┌─────────────┐       ┌─────────────┐       ┌─────────────┐
│   games     │       │  positions  │       │  mistakes   │
├─────────────┤       ├─────────────┤       ├─────────────┤
│ id (PK)     │──┐    │ id (PK)     │──┐    │ id (PK)     │
│ lichess_url │  │    │ game_id(FK) │◄─┘    │ position_id │◄─┐
│ player_*    │  │    │ ply         │       │ game_id(FK) │  │
│ opponent_*  │  │    │ fen         │       │ category    │  │
│ result      │  │    │ move_san    │       │ subcategory │  │
│ time_control│  │    │ phase       │       │ severity    │  │
│ opening_*   │  │    │ clock_*     │       │ cp_loss     │  │
│ played_at   │  │    │ eval_*      │       │ time_trouble│  │
│ pgn         │  │    │ best_move_* │       │ context_json│  │
│ analyzed_at │  │    │ move_quality│       └─────────────┘  │
└─────────────┘  │    └─────────────┘                        │
                 │           │                               │
                 │           └───────────────────────────────┘
                 │
                 │    ┌─────────────┐
                 │    │  patterns   │
                 │    ├─────────────┤
                 └───►│ id (PK)     │
                      │ player_user │
                      │ pattern_type│
                      │ occurrence_n│
                      │ avg_cp_loss │
                      │ example_ids │
                      └─────────────┘
```

## Key Design Decisions

### Why Stockfish, not LLM, for analysis?

LLMs are notoriously poor at chess calculation. They:
- Cannot reliably calculate forced lines
- Miss tactical patterns that engines see instantly
- Hallucinate legal moves

Stockfish provides:
- Accurate centipawn evaluation
- Correct best move identification
- Reliable tactical pattern detection

LLMs excel at:
- Explaining *why* a move is bad in natural language
- Connecting patterns to training suggestions
- Providing encouragement and motivation

### Why pattern-centric, not game-centric?

A player's weaknesses appear across many games. Showing "you missed 7 forks in the last month" is more actionable than showing individual game analyses.

Pattern aggregation enables:
- Identifying recurring weaknesses
- Tracking improvement over time
- Prioritizing training focus areas

### Why store raw PGN?

The PGN with clock and eval annotations is the source of truth. Storing it allows:
- Re-analysis with different Stockfish depths
- Re-extraction if parsing logic improves
- Export for other tools

### Why SQLite?

- Zero configuration
- Single file, easy backup
- Fast enough for thousands of games
- SQL queries for pattern aggregation
- No server process needed

## Configuration

Configuration flows from multiple sources (highest priority first):

```
CLI flags
    ↓
Environment variables (CAISSA_*)
    ↓
Config file (~/.config/caissa/config.toml)
    ↓
Default values
```

Key configuration:
- `lichess.username` - default user for fetching
- `stockfish.path` - engine location (auto-detected)
- `stockfish.depth` - analysis depth (default: 18)
- `analysis.*_threshold` - centipawn thresholds for move classification

## Future Extensions

### TUI (Phase 7)
- Textual-based interactive interface
- Game browser with move navigation
- Visual chess board
- Real-time analysis display

### LLM Integration
- Direct API calls to Claude/GPT
- Streaming responses
- Conversation history for follow-up questions

### Progress Tracking
- Periodic snapshots of pattern frequencies
- Trend charts over time
- Goal setting and achievement tracking
