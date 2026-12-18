"""Application logging configuration."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from .paths import get_logs_dir

_CONFIGURED = False


def setup_logging(level: int = logging.INFO, log_dir: Path | None = None) -> Path:
    """Configure root console and rotating file logging once per process."""
    global _CONFIGURED
    target_dir = log_dir or get_logs_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    log_file = target_dir / "universal_image_studio.log"

    root_logger = logging.getLogger("universal_image_studio")
    root_logger.setLevel(level)

    if not _CONFIGURED:
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler = RotatingFileHandler(
            log_file, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
        )
        file_handler.setFormatter(formatter)
        file_handler.setLevel(level)

        console_handler = logging.StreamHandler()
        console_handler.setFormatter(formatter)
        console_handler.setLevel(level)

        root_logger.addHandler(file_handler)
        root_logger.addHandler(console_handler)
        _CONFIGURED = True

    return log_file
