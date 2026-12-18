"""Safe application directory and path helpers."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from universal_image_studio.version import APP_ORG


def get_app_asset_path(filename: str) -> Path | None:
    """Resolve a bundled asset path across frozen PyInstaller and editable source runs."""
    candidates: list[Path] = []
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        candidates.append(Path(meipass) / "assets" / filename)
    candidates.append(Path(__file__).resolve().parents[3] / "assets" / filename)
    candidates.append(Path(sys.executable).resolve().parent / "assets" / filename)
    for p in candidates:
        if p.is_file():
            return p
    return None


def get_app_data_dir() -> Path:
    """Return the persistent per-user data directory for settings, logs, and DB."""
    override = os.environ.get("UIS_DATA_DIR")
    if override:
        base = Path(override)
    elif os.name == "nt":
        local_app_data = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        base = Path(local_app_data) / APP_ORG
    else:
        base = Path.home() / ".local" / "share" / APP_ORG
    base.mkdir(parents=True, exist_ok=True)
    return base


def get_logs_dir() -> Path:
    """Return the directory for rotating application logs."""
    path = get_app_data_dir() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_cache_dir() -> Path:
    """Return the thumbnail and preview cache directory."""
    path = get_app_data_dir() / "cache"
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_database_path() -> Path:
    """Return the SQLite database file path."""
    return get_app_data_dir() / "studio.db"
