"""Persistent typed application settings repository."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass

from .database import DatabaseManager


@dataclass(slots=True)
class AppSettings:
    theme: str = "dark"
    default_output_dir: str = ""
    default_quality: int = 90
    preserve_metadata: bool = True
    preserve_icc: bool = True
    confirm_overwrite: bool = True


class SettingsRepository:
    """Reads and writes AppSettings into SQLite `settings` table."""

    def __init__(self, db: DatabaseManager) -> None:
        self.db = db

    def load(self) -> AppSettings:
        defaults = asdict(AppSettings())
        with self.db.connection() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
        for row in rows:
            key = row["key"]
            if key in defaults:
                try:
                    defaults[key] = json.loads(row["value"])
                except Exception:
                    defaults[key] = row["value"]
        return AppSettings(**defaults)

    def save(self, settings: AppSettings) -> None:
        data = asdict(settings)
        with self.db.connection() as conn:
            for key, value in data.items():
                conn.execute(
                    "INSERT INTO settings (key, value) VALUES (?, ?) "
                    "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                    (key, json.dumps(value)),
                )
