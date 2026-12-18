"""Shared UI utility helpers."""

from __future__ import annotations

import logging
import os
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QLayout, QWidget

logger = logging.getLogger(__name__)


def format_bytes(size: int) -> str:
    """Format a byte count into a human-readable string."""
    if size <= 0:
        return "—"
    units = ("B", "KB", "MB", "GB")
    value = float(size)
    for unit in units:
        if value < 1024.0 or unit == units[-1]:
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024.0
    return f"{size} B"


def open_folder_in_explorer(folder: Path) -> None:
    """Open a local folder in the OS file manager."""
    folder = Path(folder)
    if not folder.is_dir():
        return
    try:
        if os.name == "nt":
            os.startfile(str(folder))
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
    except Exception as exc:
        logger.warning("Could not open folder %s: %s", folder, exc)


def replace_layout_widget(layout: QLayout, widget: QWidget) -> None:
    """Clear existing widgets from a layout and insert the target widget."""
    while layout.count():
        item = layout.takeAt(0)
        existing = item.widget()
        if existing is not None:
            existing.setParent(None)
    layout.addWidget(widget)
