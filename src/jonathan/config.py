"""Configuration and local data-directory resolution."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


APP_NAME = "Jonathan"


def default_data_dir() -> Path:
    """Return a per-user data directory without creating it."""
    override = os.environ.get("JONATHAN_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()

    local_app_data = os.environ.get("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / APP_NAME

    return Path.home() / ".local" / "share" / "jonathan"


@dataclass(frozen=True, slots=True)
class Settings:
    """Small, dependency-free settings object for the foundation milestone."""

    data_dir: Path
    log_dir: Path
    database_path: Path

    @classmethod
    def load(cls) -> "Settings":
        data_dir = default_data_dir()
        return cls(
            data_dir=data_dir,
            log_dir=data_dir / "logs",
            database_path=data_dir / "jonathan.sqlite3",
        )

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
