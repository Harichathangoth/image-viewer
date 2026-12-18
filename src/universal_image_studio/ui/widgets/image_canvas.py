"""Interactive QGraphicsView image canvas with pan, zoom, double-click fit/1:1, context menu, crop, and overlay nav."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PySide6.QtCore import QPointF, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QContextMenuEvent,
    QDragEnterEvent,
    QDropEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QGraphicsPixmapItem,
    QGraphicsScene,
    QGraphicsView,
    QMenu,
    QPushButton,
    QWidget,
)

from universal_image_studio.core.qt_bridge import numpy_to_qimage
from universal_image_studio.ui.icons import make_icon
from universal_image_studio.ui.theme import ThemePalette


def make_checkerboard_brush(tile_size: int = 12, *, dark: bool = True) -> QBrush:
    """Create a subtle checkerboard pattern for transparent image backgrounds."""
    pm = QPixmap(tile_size * 2, tile_size * 2)
    painter = QPainter(pm)
    c1 = QColor("#1A2232") if dark else QColor("#E2E8F0")
    c2 = QColor("#253044") if dark else QColor("#F8FAFC")
    painter.fillRect(0, 0, tile_size * 2, tile_size * 2, c1)
    painter.fillRect(0, 0, tile_size, tile_size, c2)
    painter.fillRect(tile_size, tile_size, tile_size, tile_size, c2)
    painter.end()
    return QBrush(pm)


class ImageCanvas(QGraphicsView):
    """High-responsiveness image canvas with pan, zoom, alpha checkerboard, floating nav, and drop."""

    zoom_changed = Signal(float)  # percentage, e.g. 100.0
    file_dropped = Signal(Path)
    crop_selected = Signal(int, int, int, int)  # x, y, w, h in image coordinates
    prev_requested = Signal()
    next_requested = Signal()
    rotate_requested = Signal()
    fullscreen_requested = Signal()

    def __init__(self, parent: QWidget | None = None, *, show_overlay_nav: bool = False) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)

        self._pixmap_item = QGraphicsPixmapItem()
        self._pixmap_item.setTransformationMode(Qt.TransformationMode.SmoothTransformation)
        self._scene.addItem(self._pixmap_item)

        self._compare_pixmap: QPixmap | None = None
        self._split_ratio: float = 0.5
        self._checker_brush = make_checkerboard_brush(dark=True)
        self._empty_text_color = QColor("#94A3B8")
        self._accent_color = QColor("#3B82F6")
        self._has_image = False
        self._zoom_factor = 1.0
        self._fit_mode = True

        self._crop_mode = False
        self._crop_origin: QPointF | None = None
        self._crop_rect: QRectF | None = None

        self._overlay_nav_enabled = show_overlay_nav
        self._nav_has_multiple = False
        self._prev_overlay = QPushButton(self)
        self._prev_overlay.setObjectName("FloatingNavButton")
        self._prev_overlay.setFixedSize(40, 40)
        self._prev_overlay.setIcon(make_icon("prev", "#F8FAFC", 20))
        self._prev_overlay.setIconSize(QSize(20, 20))
        self._prev_overlay.setToolTip("Previous Image (Left)")
        self._prev_overlay.clicked.connect(self.prev_requested)
        self._prev_overlay.setVisible(False)

        self._next_overlay = QPushButton(self)
        self._next_overlay.setObjectName("FloatingNavButton")
        self._next_overlay.setFixedSize(40, 40)
        self._next_overlay.setIcon(make_icon("next", "#F8FAFC", 20))
        self._next_overlay.setIconSize(QSize(20, 20))
        self._next_overlay.setToolTip("Next Image (Right)")
        self._next_overlay.clicked.connect(self.next_requested)
        self._next_overlay.setVisible(False)

        self.setRenderHints(
            QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform
        )
        self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.setBackgroundBrush(QColor("#0B0F19"))
        self.setAcceptDrops(True)
        self.setFrameShape(QGraphicsView.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

    def apply_theme(self, palette: ThemePalette) -> None:
        """Update canvas background, checkerboard, overlay icons, and accent colors for the active theme."""
        is_dark = palette.name != "light"
        self._checker_brush = make_checkerboard_brush(dark=is_dark)
        self._empty_text_color = QColor(palette.text_secondary)
        self._accent_color = QColor(palette.primary)
        self.setBackgroundBrush(QColor(palette.bg_main))
        self._prev_overlay.setIcon(make_icon("prev", palette.text_main, 20))
        self._next_overlay.setIcon(make_icon("next", palette.text_main, 20))
        self.viewport().update()

    @property
    def zoom_percent(self) -> float:
        return self._zoom_factor * 100.0

    @property
    def is_crop_mode(self) -> bool:
        return self._crop_mode

    def set_navigation_available(self, has_multiple: bool) -> None:
        self._nav_has_multiple = bool(has_multiple)
        show = self._overlay_nav_enabled and self._nav_has_multiple and self._has_image
        self._prev_overlay.setVisible(show)
        self._next_overlay.setVisible(show)

    def set_crop_mode(self, enabled: bool) -> None:
        self._crop_mode = bool(enabled)
        if self._crop_mode:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.viewport().setCursor(Qt.CursorShape.CrossCursor)
        else:
            self._crop_origin = None
            self._crop_rect = None
            self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            self.viewport().unsetCursor()
            self.viewport().update()

    def set_pixels(self, pixels: np.ndarray, *, reset_view: bool = True) -> None:
        qimg = numpy_to_qimage(pixels)
        self.set_pixmap(QPixmap.fromImage(qimg), reset_view=reset_view)

    def set_pixmap(self, pixmap: QPixmap, *, reset_view: bool = True) -> None:
        self._pixmap_item.setPixmap(pixmap)
        self._compare_pixmap = None
        self._crop_rect = None
        self._has_image = not pixmap.isNull()
        rect = QRectF(pixmap.rect())
        self._scene.setSceneRect(rect)
        if reset_view and self._has_image:
            self.fit_to_screen()
        self.set_navigation_available(self._nav_has_multiple)

    def set_comparison(self, original: np.ndarray, compressed: np.ndarray, split_ratio: float = 0.5) -> None:
        """Render an interactive before/after comparison on the canvas."""
        orig_pm = QPixmap.fromImage(numpy_to_qimage(original))
        comp_pm = QPixmap.fromImage(numpy_to_qimage(compressed))
        self._pixmap_item.setPixmap(orig_pm)
        self._compare_pixmap = comp_pm
        self._split_ratio = max(0.0, min(1.0, split_ratio))
        self._has_image = not orig_pm.isNull()
        self._scene.setSceneRect(QRectF(orig_pm.rect()))
        self.fit_to_screen()
        self.viewport().update()

    def set_split_ratio(self, ratio: float) -> None:
        self._split_ratio = max(0.0, min(1.0, ratio))
        self.viewport().update()

    def clear_image(self) -> None:
        self._pixmap_item.setPixmap(QPixmap())
        self._compare_pixmap = None
        self._crop_rect = None
        self._has_image = False
        self._scene.setSceneRect(QRectF())
        self.set_navigation_available(False)

    def fit_to_screen(self) -> None:
        if not self._has_image:
            return
        self._fit_mode = True
        self.resetTransform()
        rect = self._pixmap_item.boundingRect()
        if rect.isEmpty():
            return
        self.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)
        self._zoom_factor = self.transform().m11()
        self.zoom_changed.emit(self.zoom_percent)

    def actual_size(self) -> None:
        if not self._has_image:
            return
        self._fit_mode = False
        self.resetTransform()
        self._zoom_factor = 1.0
        self.zoom_changed.emit(100.0)

    def toggle_fit_or_actual(self) -> None:
        if not self._has_image:
            return
        if self._fit_mode or abs(self._zoom_factor - 1.0) > 0.02:
            if self._fit_mode:
                self.actual_size()
            else:
                self.fit_to_screen()
        else:
            self.fit_to_screen()

    def copy_to_clipboard(self) -> bool:
        pm = self._pixmap_item.pixmap()
        if pm.isNull():
            return False
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setPixmap(pm)
            return True
        return False

    def zoom_by(self, factor: float) -> None:
        if not self._has_image:
            return
        self._fit_mode = False
        new_zoom = max(0.05, min(32.0, self._zoom_factor * factor))
        applied = new_zoom / self._zoom_factor
        self.scale(applied, applied)
        self._zoom_factor = new_zoom
        self.zoom_changed.emit(self.zoom_percent)

    def zoom_in(self) -> None:
        self.zoom_by(1.25)

    def zoom_out(self) -> None:
        self.zoom_by(0.8)

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:
        super().drawBackground(painter, rect)
        if self._has_image:
            img_rect = self._pixmap_item.boundingRect().intersected(rect)
            if not img_rect.isEmpty():
                painter.fillRect(img_rect, self._checker_brush)

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        if not self._has_image and not self._overlay_nav_enabled:
            return
        if not self._has_image:
            vp = self.viewport()
            p = QPainter(vp)
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(self._empty_text_color)
            p.drawText(
                vp.rect(),
                Qt.AlignmentFlag.AlignCenter,
                "Drop an image or folder here — or click Open Image",
            )
            p.end()

    def drawForeground(self, painter: QPainter, rect: QRectF) -> None:
        super().drawForeground(painter, rect)
        if self._compare_pixmap is not None and self._has_image:
            img_rect = self._pixmap_item.boundingRect()
            split_x = img_rect.left() + img_rect.width() * self._split_ratio
            right_rect = QRectF(split_x, img_rect.top(), img_rect.right() - split_x, img_rect.height())
            painter.save()
            painter.setClipRect(right_rect)
            painter.drawPixmap(img_rect.toRect(), self._compare_pixmap)
            painter.restore()
            painter.setPen(self._accent_color)
            painter.drawLine(QPointF(split_x, img_rect.top()), QPointF(split_x, img_rect.bottom()))

        if self._crop_mode and self._crop_rect is not None and self._has_image:
            pen = QPen(self._accent_color, 2, Qt.PenStyle.DashLine)
            pen.setCosmetic(True)
            painter.setPen(pen)
            fill = QColor(self._accent_color)
            fill.setAlpha(40)
            painter.setBrush(fill)
            painter.drawRect(self._crop_rect)

    def _clamp_to_image(self, scene_pt: QPointF) -> QPointF:
        bounds = self._pixmap_item.boundingRect()
        x = max(bounds.left(), min(bounds.right(), scene_pt.x()))
        y = max(bounds.top(), min(bounds.bottom(), scene_pt.y()))
        return QPointF(x, y)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if not self._crop_mode and self._has_image and event.button() == Qt.MouseButton.LeftButton:
            self.toggle_fit_or_actual()
            event.accept()
            return
        super().mouseDoubleClickEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._crop_mode and self._has_image and event.button() == Qt.MouseButton.LeftButton:
            pt = self._clamp_to_image(self.mapToScene(event.pos()))
            self._crop_origin = pt
            self._crop_rect = QRectF(pt, pt)
            self.viewport().update()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._crop_mode and self._crop_origin is not None:
            pt = self._clamp_to_image(self.mapToScene(event.pos()))
            self._crop_rect = QRectF(self._crop_origin, pt).normalized()
            self.viewport().update()
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if self._crop_mode and self._crop_origin is not None and event.button() == Qt.MouseButton.LeftButton:
            pt = self._clamp_to_image(self.mapToScene(event.pos()))
            rect = QRectF(self._crop_origin, pt).normalized()
            self._crop_origin = None
            self._crop_rect = rect
            self.viewport().update()
            aligned: QRect = rect.toAlignedRect()
            if aligned.width() >= 2 and aligned.height() >= 2:
                self.crop_selected.emit(aligned.x(), aligned.y(), aligned.width(), aligned.height())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:
        if not self._has_image or self._crop_mode:
            super().contextMenuEvent(event)
            return
        menu = QMenu(self)
        fit_act = QAction("Fit to Screen", menu)
        fit_act.triggered.connect(self.fit_to_screen)
        actual_act = QAction("Actual Size (1:1)", menu)
        actual_act.triggered.connect(self.actual_size)
        rot_act = QAction("Rotate 90°", menu)
        rot_act.triggered.connect(self.rotate_requested)
        copy_act = QAction("Copy Image", menu)
        copy_act.triggered.connect(self.copy_to_clipboard)
        fs_act = QAction("Toggle Fullscreen", menu)
        fs_act.triggered.connect(self.fullscreen_requested)

        menu.addAction(fit_act)
        menu.addAction(actual_act)
        menu.addSeparator()
        menu.addAction(rot_act)
        menu.addAction(copy_act)
        menu.addSeparator()
        menu.addAction(fs_act)
        menu.exec(event.globalPos())

    def wheelEvent(self, event: QWheelEvent) -> None:
        if not self._has_image:
            super().wheelEvent(event)
            return
        delta = event.angleDelta().y()
        if delta > 0:
            self.zoom_in()
        elif delta < 0:
            self.zoom_out()
        event.accept()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._position_overlay_nav()
        if self._fit_mode and self._has_image:
            self.fit_to_screen()

    def _position_overlay_nav(self) -> None:
        if not self._overlay_nav_enabled:
            return
        y = max(12, (self.height() - self._prev_overlay.height()) // 2)
        self._prev_overlay.move(14, y)
        self._next_overlay.move(max(14, self.width() - self._next_overlay.width() - 14), y)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    event.acceptProposedAction()
                    return
        super().dragEnterEvent(event)

    def dragMoveEvent(self, event) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            return
        super().dragMoveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    self.file_dropped.emit(Path(url.toLocalFile()))
                    event.acceptProposedAction()
                    return
        super().dropEvent(event)
