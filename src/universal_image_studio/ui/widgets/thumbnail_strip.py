"""Bottom folder thumbnail filmstrip with horizontal wheel scrolling, folder context, and lazy loading."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap, QWheelEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from universal_image_studio.ui.icons import make_icon
from universal_image_studio.ui.theme import ThemePalette


class _FilmstripListWidget(QListWidget):
    """Horizontal icon-mode list that translates vertical wheel deltas into horizontal scrolling."""

    def wheelEvent(self, event: QWheelEvent) -> None:
        bar = self.horizontalScrollBar()
        delta = event.angleDelta().y() or event.angleDelta().x()
        if delta != 0 and bar is not None:
            step = max(36, self.gridSize().width())
            offset = -step if delta > 0 else step
            bar.setValue(bar.value() + offset)
            event.accept()
            return
        super().wheelEvent(event)


def _make_placeholder_icon(size: QSize, bg_hex: str, border_hex: str) -> QIcon:
    pm = QPixmap(size)
    pm.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(QColor(bg_hex))
    painter.setPen(QColor(border_hex))
    painter.drawRoundedRect(1, 1, size.width() - 2, size.height() - 2, 6, 6)
    painter.end()
    return QIcon(pm)


class ThumbnailStrip(QWidget):
    """Horizontal thumbnail filmstrip with folder label, inline filter, wheel scroll, and lazy loading."""

    file_activated = Signal(Path)
    thumbnails_needed = Signal(list)  # list[Path]
    filter_changed = Signal(str)

    _ICON_SIZE = QSize(78, 58)
    _GRID_SIZE = QSize(104, 92)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("ThumbnailStrip")
        self.setFixedHeight(154)

        self._items_by_path: dict[Path, QListWidgetItem] = {}
        self._loaded_thumbs: set[Path] = set()
        self._ordered_paths: list[Path] = []
        self._requested_paths: set[Path] = set()
        self._placeholder_icon = _make_placeholder_icon(self._ICON_SIZE, "#0F172A", "#243044")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        header_row = QHBoxLayout()
        header_row.setSpacing(8)
        self.title_label = QLabel("Folder", self)
        self.title_label.setObjectName("SectionTitle")
        self.count_label = QLabel("0 images", self)
        self.count_label.setObjectName("MutedLabel")

        self.scroll_left_btn = QPushButton(self)
        self.scroll_left_btn.setObjectName("ToolButton")
        self.scroll_left_btn.setFixedSize(26, 26)
        self.scroll_left_btn.setToolTip("Scroll Left")
        self.scroll_left_btn.setIcon(make_icon("prev", "#94A3B8", 15))
        self.scroll_left_btn.clicked.connect(lambda: self._scroll_by(-3))

        self.scroll_right_btn = QPushButton(self)
        self.scroll_right_btn.setObjectName("ToolButton")
        self.scroll_right_btn.setFixedSize(26, 26)
        self.scroll_right_btn.setToolTip("Scroll Right")
        self.scroll_right_btn.setIcon(make_icon("next", "#94A3B8", 15))
        self.scroll_right_btn.clicked.connect(lambda: self._scroll_by(3))

        self.filter_input = QLineEdit(self)
        self.filter_input.setPlaceholderText("Filter folder...")
        self.filter_input.setClearButtonEnabled(True)
        self.filter_input.setMaximumWidth(210)
        self.filter_input.textChanged.connect(self.filter_changed)

        header_row.addWidget(self.title_label)
        header_row.addWidget(self.count_label)
        header_row.addStretch(1)
        header_row.addWidget(self.scroll_left_btn)
        header_row.addWidget(self.scroll_right_btn)
        header_row.addWidget(self.filter_input)
        layout.addLayout(header_row)

        self.list_widget = _FilmstripListWidget(self)
        self.list_widget.setObjectName("ThumbnailList")
        self.list_widget.setViewMode(QListWidget.ViewMode.IconMode)
        self.list_widget.setFlow(QListWidget.Flow.LeftToRight)
        self.list_widget.setWrapping(False)
        self.list_widget.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list_widget.setMovement(QListWidget.Movement.Static)
        self.list_widget.setUniformItemSizes(True)
        self.list_widget.setWordWrap(False)
        self.list_widget.setTextElideMode(Qt.TextElideMode.ElideMiddle)
        self.list_widget.setIconSize(self._ICON_SIZE)
        self.list_widget.setGridSize(self._GRID_SIZE)
        self.list_widget.setSpacing(6)
        self.list_widget.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list_widget.setHorizontalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.list_widget.itemClicked.connect(self._on_item_clicked)
        self.list_widget.horizontalScrollBar().valueChanged.connect(lambda _v: self.request_visible_thumbnails())
        layout.addWidget(self.list_widget, 1)

    def apply_theme(self, palette: ThemePalette) -> None:
        self._placeholder_icon = _make_placeholder_icon(
            self._ICON_SIZE, palette.bg_input, palette.border_subtle
        )
        for path, item in self._items_by_path.items():
            if path not in self._loaded_thumbs:
                item.setIcon(self._placeholder_icon)
        self.scroll_left_btn.setIcon(make_icon("prev", palette.text_secondary, 15))
        self.scroll_right_btn.setIcon(make_icon("next", palette.text_secondary, 15))

    def set_folder_files(
        self,
        paths: list[Path],
        current: Path | None = None,
        *,
        folder_name: str | None = None,
        total_count: int | None = None,
    ) -> None:
        self.list_widget.clear()
        self._items_by_path.clear()
        self._loaded_thumbs.clear()
        self._ordered_paths = list(paths)
        self._requested_paths.clear()

        if folder_name:
            self.title_label.setText(folder_name)
        elif paths:
            self.title_label.setText(paths[0].parent.name or "Folder")
        else:
            self.title_label.setText("Folder")

        selected_item: QListWidgetItem | None = None
        for path in paths:
            item = QListWidgetItem(self._placeholder_icon, path.name)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setToolTip(str(path))
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            self.list_widget.addItem(item)
            self._items_by_path[path] = item
            if current is not None and path == current:
                selected_item = item

        if selected_item is not None:
            self.list_widget.setCurrentItem(selected_item)
            self.list_widget.scrollToItem(selected_item, QAbstractItemView.ScrollHint.PositionAtCenter)

        if total_count is not None and total_count != len(paths):
            self.count_label.setText(f"· {len(paths)} of {total_count} images")
        else:
            noun = "image" if len(paths) == 1 else "images"
            self.count_label.setText(f"· {len(paths)} {noun}")
        self.request_visible_thumbnails()

    def request_visible_thumbnails(self, lookahead: int = 12) -> None:
        if not self._ordered_paths:
            return
        grid_w = max(48, self.list_widget.gridSize().width())
        vp_w = max(grid_w, self.list_widget.viewport().width())
        scroll_x = self.list_widget.horizontalScrollBar().value()

        first_idx = max(0, (scroll_x // grid_w) - 2)
        visible_count = max(12, (vp_w // grid_w) + 2)
        end_idx = min(len(self._ordered_paths), first_idx + visible_count + lookahead)

        needed: list[Path] = []
        for idx in range(first_idx, end_idx):
            p = self._ordered_paths[idx]
            if p not in self._requested_paths:
                self._requested_paths.add(p)
                needed.append(p)
        if needed:
            self.thumbnails_needed.emit(needed)

    def set_thumbnail(self, path: Path, pixmap: QPixmap) -> None:
        item = self._items_by_path.get(path)
        if item is not None and not pixmap.isNull():
            item.setIcon(QIcon(pixmap))
            self._loaded_thumbs.add(path)

    def select_path(self, path: Path) -> None:
        item = self._items_by_path.get(path)
        if item is not None:
            self.list_widget.setCurrentItem(item)
            self.list_widget.scrollToItem(item, QAbstractItemView.ScrollHint.PositionAtCenter)
            self.request_visible_thumbnails()

    def _scroll_by(self, items: int) -> None:
        bar = self.list_widget.horizontalScrollBar()
        if bar is not None:
            bar.setValue(bar.value() + items * self._GRID_SIZE.width())

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.request_visible_thumbnails()

    def _on_item_clicked(self, item: QListWidgetItem) -> None:
        raw_path = item.data(Qt.ItemDataRole.UserRole)
        if raw_path:
            self.file_activated.emit(Path(raw_path))
