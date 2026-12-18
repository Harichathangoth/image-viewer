"""Minimal global top toolbar widget."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QPushButton,
    QWidget,
)

from universal_image_studio.ui.icons import make_icon


class TopToolbar(QWidget):
    """Focused global header with Open File, Open Folder, Quick View, and Theme toggle."""

    open_file_clicked = Signal()
    open_folder_clicked = Signal()
    quick_view_clicked = Signal()
    theme_toggle_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TopToolbar")
        self.setFixedHeight(48)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 6, 14, 6)
        layout.setSpacing(8)

        self.open_btn = QPushButton("Open Image", self)
        self.open_btn.setObjectName("PrimaryButton")
        self.open_btn.setIcon(make_icon("open", "#FFFFFF", 16))
        self.open_btn.clicked.connect(self.open_file_clicked)

        self.folder_btn = QPushButton("Open Folder", self)
        self.folder_btn.setIcon(make_icon("open", "#E2E8F0", 16))
        self.folder_btn.clicked.connect(self.open_folder_clicked)

        layout.addWidget(self.open_btn)
        layout.addWidget(self.folder_btn)
        layout.addStretch(1)

        self.quick_view_btn = QPushButton("Quick View", self)
        self.quick_view_btn.setObjectName("ToolButton")
        self.quick_view_btn.setToolTip("Distraction-free Photos-style viewer mode")
        self.quick_view_btn.clicked.connect(self.quick_view_clicked)

        self.theme_btn = QPushButton("Theme", self)
        self.theme_btn.setObjectName("ToolButton")
        self.theme_btn.setIcon(make_icon("theme", "#E2E8F0", 16))
        self.theme_btn.clicked.connect(self.theme_toggle_clicked)

        layout.addWidget(self.quick_view_btn)
        layout.addWidget(self.theme_btn)

    def refresh_icons(self, color: str, button_color: str | None = None) -> None:
        self.folder_btn.setIcon(make_icon("open", button_color or color, 16))
        self.theme_btn.setIcon(make_icon("theme", color, 16))
