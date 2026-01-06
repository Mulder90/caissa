"""Configuration management for Caissa."""

import shutil
import tomllib
from pathlib import Path
from typing import Self

from pydantic import BaseModel, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


def get_default_config_dir() -> Path:
    """Get the default configuration directory."""
    return Path.home() / ".config" / "caissa"


def get_default_data_dir() -> Path:
    """Get the default data directory."""
    return Path.home() / ".local" / "share" / "caissa"


class LichessSettings(BaseModel):
    """Lichess API settings."""

    username: str = ""
    token: str | None = None
    default_time_controls: list[str] = Field(default_factory=lambda: ["blitz", "rapid"])
    rated_only: bool = True


class StockfishSettings(BaseModel):
    """Stockfish engine settings."""

    path: str = ""
    depth: int = 18
    threads: int = 2
    hash_mb: int = 256

    def find_stockfish(self) -> Path | None:
        """Auto-detect Stockfish installation."""
        if self.path:
            p = Path(self.path)
            if p.exists():
                return p

        common_paths = [
            Path("/usr/local/bin/stockfish"),
            Path("/usr/bin/stockfish"),
            Path("/opt/homebrew/bin/stockfish"),
            Path.home() / ".local" / "bin" / "stockfish",
        ]

        for path in common_paths:
            if path.exists():
                return path

        found = shutil.which("stockfish")
        if found:
            return Path(found)

        return None


class AnalysisSettings(BaseModel):
    """Analysis threshold settings."""

    inaccuracy_threshold: int = 50
    mistake_threshold: int = 100
    blunder_threshold: int = 200
    time_trouble_seconds: int = 30


class DatabaseSettings(BaseModel):
    """Database settings."""

    path: str = str(get_default_data_dir() / "caissa.db")


class BooksSettings(BaseModel):
    """Opening book settings."""

    path: str = str(get_default_data_dir() / "books" / "gm2600.bin")
    download_url: str = "https://github.com/DannyStoll1/chess-opening-prep/raw/main/gm2600.bin"


class CaissaConfig(BaseSettings):
    """Main configuration container."""

    model_config = SettingsConfigDict(
        env_prefix="CAISSA_",
        env_nested_delimiter="__",
    )

    lichess: LichessSettings = Field(default_factory=LichessSettings)
    stockfish: StockfishSettings = Field(default_factory=StockfishSettings)
    analysis: AnalysisSettings = Field(default_factory=AnalysisSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    books: BooksSettings = Field(default_factory=BooksSettings)

    @classmethod
    def get_config_path(cls) -> Path:
        """Get the configuration file path."""
        return get_default_config_dir() / "config.toml"

    @classmethod
    def load(cls) -> Self:
        """Load configuration from file and environment."""
        config_path = cls.get_config_path()

        if config_path.exists():
            with open(config_path, "rb") as f:
                file_config = tomllib.load(f)
        else:
            file_config = {}

        return cls(**file_config)

    def save(self) -> None:
        """Save configuration to file."""
        config_path = self.get_config_path()
        config_path.parent.mkdir(parents=True, exist_ok=True)

        # Convert to TOML-compatible dict
        config_dict = self.model_dump(exclude_none=True)

        # Write TOML manually (tomllib is read-only)
        lines = []
        for section, values in config_dict.items():
            lines.append(f"[{section}]")
            if isinstance(values, dict):
                for key, value in values.items():
                    if isinstance(value, str):
                        lines.append(f'{key} = "{value}"')
                    elif isinstance(value, bool):
                        lines.append(f"{key} = {str(value).lower()}")
                    elif isinstance(value, list):
                        formatted = ", ".join(f'"{v}"' for v in value)
                        lines.append(f"{key} = [{formatted}]")
                    else:
                        lines.append(f"{key} = {value}")
            lines.append("")

        config_path.write_text("\n".join(lines))

    def ensure_directories(self) -> None:
        """Ensure all required directories exist."""
        get_default_config_dir().mkdir(parents=True, exist_ok=True)
        get_default_data_dir().mkdir(parents=True, exist_ok=True)
        (get_default_data_dir() / "books").mkdir(parents=True, exist_ok=True)

        # Ensure database directory exists
        db_path = Path(self.database.path)
        db_path.parent.mkdir(parents=True, exist_ok=True)


# Global config instance (lazy loaded)
_config: CaissaConfig | None = None


def get_config() -> CaissaConfig:
    """Get the global configuration instance."""
    global _config
    if _config is None:
        _config = CaissaConfig.load()
    return _config


def reload_config() -> CaissaConfig:
    """Reload configuration from file."""
    global _config
    _config = CaissaConfig.load()
    return _config
