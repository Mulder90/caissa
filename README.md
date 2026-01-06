# Caissa - Chess Weakness Analyzer

Analyze your Lichess games to identify recurring weakness patterns and get coaching insights.

## Prerequisites

- **Python 3.13+**
- **Stockfish** chess engine (install via `brew install stockfish` on macOS)
- **uv** package manager (recommended) or pip

## Setup

### Option A: Using uv (Recommended)

```bash
# Install uv if you don't have it
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create virtual environment and install dependencies
uv venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install the project in development mode
uv pip install -e .
```

### Option B: Using pip/venv

```bash
# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate  # On Windows: .venv\Scripts\activate

# Install the project in development mode
pip install -e .
```

## Verify Installation

```bash
# Check the CLI works
caissa --help

# Should show:
# Usage: caissa [OPTIONS] COMMAND [ARGS]...
#
# Commands:
#   analyze  Analyze games with Stockfish
#   config   Manage configuration
#   fetch    Fetch games from Lichess
#   init     Initialize Caissa...
#   report   Generate reports
```

## Quick Start

### Phase 1: Initialize

```bash
# Run initialization (creates config, database, downloads opening book)
caissa init

# View configuration
caissa config show

# Set your Lichess username if not set during init
caissa config set lichess.username YOUR_USERNAME
```

### Phase 2: Fetch Games

```bash
# Fetch your last 50 games
caissa fetch games YOUR_USERNAME --max 50

# Fetch only rapid games since a date
caissa fetch games YOUR_USERNAME --time-control rapid --since 2024-01-01

# Fetch a single game by ID
caissa fetch game GAME_ID
```

### Phase 3-4: Analysis

```bash
# Analyze all fetched games with Stockfish
caissa analyze

# Analyze a specific game
caissa analyze game GAME_ID --depth 18

# Re-analyze already analyzed games
caissa analyze --force
```

### Phase 5-6: Pattern Detection & Reports (Coming Soon)

```bash
# View weakness patterns (not yet implemented)
caissa report summary

# Generate LLM prompts (not yet implemented)
caissa report prompt missed_fork
```

## Development

```bash
# Install with dev dependencies
uv pip install -e ".[dev]"

# Run tests
pytest

# Type checking
mypy src/caissa

# Linting
ruff check src/caissa
```

## Project Structure

```
caissa/
├── src/caissa/
│   ├── cli/          # Command-line interface (Typer)
│   ├── core/         # Config and data models
│   ├── ingestion/    # Lichess API client
│   ├── extraction/   # PGN parsing
│   ├── analysis/     # Stockfish evaluation
│   ├── patterns/     # Pattern detection
│   ├── synthesis/    # LLM prompt generation
│   └── persistence/  # SQLite database
├── docs/             # Documentation
├── tests/
└── PLAN.md           # Implementation roadmap
```

**User data** is stored in `~/.local/share/caissa/`:
- `caissa.db` - SQLite database
- `books/gm2600.bin` - Opening book (auto-downloaded)

## Configuration

Configuration is stored at `~/.config/caissa/config.toml`:

```toml
[lichess]
username = "your_username"
default_time_controls = ["blitz", "rapid"]

[stockfish]
path = ""  # Auto-detected if empty
depth = 18

[analysis]
blunder_threshold = 200  # centipawns
time_trouble_seconds = 30
```

## Implementation Status

See [PLAN.md](PLAN.md) for detailed implementation phases.

- [x] Phase 1: Foundation (config, database, CLI skeleton)
- [x] Phase 2: Ingestion (Lichess API client, fetch command)
- [x] Phase 3: Extraction (PGN parsing, phase detection)
- [x] Phase 4: Analysis (Stockfish evaluation)
- [ ] Phase 5: Pattern Detection
- [ ] Phase 6: Reporting
- [ ] Phase 7: TUI (Post-MVP)
