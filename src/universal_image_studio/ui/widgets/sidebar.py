"""Slim left navigation sidebar with 3 core workspaces and bottom-pinned Settings."""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from universal_image_studio.core.paths import get_app_asset_path
from universal_image_studio.ui.icons import make_icon
from universal_image_studio.version import APP_NAME, APP_VERSION


@dataclass(frozen=True, slots=True)
class NavItem:
    key: str
    label: str
    icon_name: str


PRIMARY_NAV_ITEMS: tuple[NavItem, ...] = (
    NavItem("viewer", "Viewer", "viewer"),
    NavItem("convert", "Convert && Compress", "converter"),
    NavItem("batch", "Batch", "batch"),
)

SETTINGS_NAV_ITEM = NavItem("settings", "Settings", "settings")
NAV_ITEMS: tuple[NavItem, ...] = (*PRIMARY_NAV_ITEMS, SETTINGS_NAV_ITEM)


class Sidebar(QWidget):
    """Slim vertical navigation rail with primary workspaces and bottom Settings."""

    page_selected = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setFixedWidth(196)

        self._buttons: dict[str, QPushButton] = {}
        self._active_key = "viewer"
        self._icon_color = "#94A3B8"
        self._active_icon_color = "#F8FAFC"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 14, 12, 12)
        layout.setSpacing(6)

        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        brand_icon_lbl = QLabel(self)
        icon_asset = get_app_asset_path("app_icon.png") or get_app_asset_path("app_icon.ico")
        if icon_asset is not None:
            pm = QPixmap(str(icon_asset))
            if not pm.isNull():
                brand_icon_lbl.setPixmap(
                    pm.scaled(30, 30, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
                )
        brand_icon_lbl.setFixedSize(30, 30)

        brand_text = QVBoxLayout()
        brand_text.setSpacing(1)
        brand_title = QLabel(APP_NAME, self)
        brand_title.setObjectName("BrandTitle")
        brand_sub = QLabel(f"v{APP_VERSION}", self)
        brand_sub.setObjectName("BrandSubtitle")
        brand_text.addWidget(brand_title)
        brand_text.addWidget(brand_sub)

        brand_row.addWidget(brand_icon_lbl)
        brand_row.addLayout(brand_text, 1)
        layout.addLayout(brand_row)

        divider = QFrame(self)
        divider.setObjectName("SidebarDivider")
        divider.setFrameShape(QFrame.Shape.NoFrame)
        layout.addWidget(divider)

        for item in PRIMARY_NAV_ITEMS:
            btn = self._create_nav_button(item)
            layout.addWidget(btn)

        layout.addStretch(1)

        bottom_divider = QFrame(self)
        bottom_divider.setObjectName("SidebarDivider")
        bottom_divider.setFrameShape(QFrame.Shape.NoFrame)
        layout.addWidget(bottom_divider)

        settings_btn = self._create_nav_button(SETTINGS_NAV_ITEM)
        layout.addWidget(settings_btn)

    def _create_nav_button(self, item: NavItem) -> QPushButton:
        btn = QPushButton(item.label, self)
        btn.setObjectName("NavButton")
        btn.setIcon(make_icon(item.icon_name))
        btn.setProperty("active", item.key == self._active_key)
        btn.clicked.connect(lambda _checked=False, k=item.key: self.select_page(k))
        self._buttons[item.key] = btn
        return btn

    @property
    def active_key(self) -> str:
        return self._active_key

    def select_page(self, key: str) -> None:
        if key not in self._buttons:
            return
        self._active_key = key
        for btn_key, btn in self._buttons.items():
            btn.setProperty("active", btn_key == key)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
        self.refresh_icons(self._icon_color, self._active_icon_color)
        self.page_selected.emit(key)

    def refresh_icons(self, color: str, active_color: str | None = None) -> None:
        self._icon_color = color
        if active_color:
            self._active_icon_color = active_color
        for item in NAV_ITEMS:
            icon_color = self._active_icon_color if item.key == self._active_key else self._icon_color
            self._buttons[item.key].setIcon(make_icon(item.icon_name, color=icon_color))
