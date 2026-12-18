"""Floating non-blocking toast notifications anchored to the main window."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Sequence

from PySide6.QtCore import QEasingCurve, QEvent, QObject, QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from universal_image_studio.ui.icons import make_icon
from universal_image_studio.ui.theme import ThemePalette, get_active_palette


def _toast_colors(kind: str, palette: ThemePalette) -> tuple[str, str, str]:
    mapping = {
        "success": ("check", palette.success, "rgba(5, 150, 105, 0.12)" if palette.name == "light" else "rgba(16, 185, 129, 0.16)"),
        "info": ("info", palette.primary, "rgba(37, 99, 235, 0.12)" if palette.name == "light" else "rgba(59, 130, 246, 0.16)"),
        "warning": ("warning", palette.warning, "rgba(217, 119, 6, 0.12)" if palette.name == "light" else "rgba(245, 158, 11, 0.16)"),
        "error": ("error", palette.danger, "rgba(220, 38, 38, 0.12)" if palette.name == "light" else "rgba(239, 68, 68, 0.16)"),
    }
    return mapping.get(kind, mapping["info"])


@dataclass(frozen=True, slots=True)
class ToastAction:
    """Action button inside a floating toast notification."""

    label: str
    callback: Callable[[], None]
    primary: bool = False


class ToastNotification(QFrame):
    """Single floating toast card with icon, message, optional actions, and smooth fade."""

    closed = Signal(object)

    def __init__(
        self,
        parent: QWidget,
        *,
        kind: str,
        title: str,
        message: str = "",
        actions: Sequence[ToastAction] = (),
        duration_ms: int = 4500,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("ToastCard")
        self.setProperty("kind", kind)
        self.setMinimumWidth(310)
        self.setMaximumWidth(400)
        self._closing = False
        self._duration_ms = max(1200, duration_ms)

        palette = get_active_palette()
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(24)
        shadow.setOffset(0, 6)
        shadow.setColor(QColor(0, 0, 0, 42 if palette.name == "light" else 110))
        self.setGraphicsEffect(shadow)

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 12, 12, 12)
        root.setSpacing(8)

        top = QHBoxLayout()
        top.setSpacing(10)

        icon_name, icon_fg, badge_bg = _toast_colors(kind, palette)
        badge = QLabel(self)
        badge.setFixedSize(28, 28)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setPixmap(make_icon(icon_name, icon_fg, 15).pixmap(15, 15))
        badge.setStyleSheet(
            f"background-color: {badge_bg}; border: 1px solid {icon_fg}; border-radius: 14px;"
        )

        text_col = QVBoxLayout()
        text_col.setSpacing(2)
        title_lbl = QLabel(title, self)
        title_lbl.setObjectName("SectionTitle")
        title_lbl.setWordWrap(True)
        text_col.addWidget(title_lbl)

        if message:
            msg_lbl = QLabel(message, self)
            msg_lbl.setObjectName("MutedLabel")
            msg_lbl.setWordWrap(True)
            text_col.addWidget(msg_lbl)

        close_btn = QPushButton(self)
        close_btn.setObjectName("ToolButton")
        close_btn.setFixedSize(24, 24)
        close_btn.setIcon(make_icon("close", palette.text_secondary, 12))
        close_btn.clicked.connect(self.dismiss)

        top.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        top.addLayout(text_col, 1)
        top.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(top)

        if actions:
            btn_row = QHBoxLayout()
            btn_row.setSpacing(6)
            btn_row.addStretch(1)
            for act in actions:
                btn = QPushButton(act.label, self)
                if act.primary:
                    btn.setObjectName("PrimaryButton")
                btn.clicked.connect(lambda _c=False, cb=act.callback: self._trigger_action(cb))
                btn_row.addWidget(btn)
            root.addLayout(btn_row)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.dismiss)
        self._timer.start(self._duration_ms)

        self.adjustSize()

    def _trigger_action(self, cb: Callable[[], None]) -> None:
        self.dismiss()
        cb()

    def enterEvent(self, event) -> None:
        self._timer.stop()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:
        if not self._closing:
            self._timer.start(1800)
        super().leaveEvent(event)

    def dismiss(self) -> None:
        if self._closing:
            return
        self._closing = True
        self._timer.stop()
        effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(effect)
        anim = QPropertyAnimation(effect, b"opacity", self)
        anim.setDuration(180)
        anim.setStartValue(1.0)
        anim.setEndValue(0.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        anim.finished.connect(self._finalize_close)
        self._fade_anim = anim
        anim.start()

    def _finalize_close(self) -> None:
        self.closed.emit(self)
        self.deleteLater()


class ToastManager(QObject):
    """Positions and stacks floating ToastNotification cards inside a host window."""

    def __init__(self, host: QWidget) -> None:
        super().__init__(host)
        self._host = host
        self._toasts: list[ToastNotification] = []
        self._host.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if watched is self._host and event.type() in (QEvent.Type.Resize, QEvent.Type.Show):
            self._reposition_all()
        return super().eventFilter(watched, event)

    def show_toast(
        self,
        kind: str,
        title: str,
        message: str = "",
        *,
        actions: Sequence[ToastAction] = (),
        duration_ms: int = 4500,
    ) -> ToastNotification:
        # Cap stacked toasts cleanly
        if len(self._toasts) >= 3:
            self._toasts[0].dismiss()
        toast = ToastNotification(
            self._host,
            kind=kind,
            title=title,
            message=message,
            actions=actions,
            duration_ms=duration_ms,
        )
        toast.closed.connect(self._on_toast_closed)
        self._toasts.append(toast)
        toast.show()
        toast.raise_()
        self._reposition_all()
        return toast

    def success(
        self,
        title: str,
        message: str = "",
        *,
        actions: Sequence[ToastAction] = (),
        duration_ms: int = 5000,
    ) -> ToastNotification:
        return self.show_toast("success", title, message, actions=actions, duration_ms=duration_ms)

    def info(self, title: str, message: str = "", *, duration_ms: int = 3800) -> ToastNotification:
        return self.show_toast("info", title, message, duration_ms=duration_ms)

    def warning(self, title: str, message: str = "", *, duration_ms: int = 5000) -> ToastNotification:
        return self.show_toast("warning", title, message, duration_ms=duration_ms)

    def error(self, title: str, message: str = "", *, duration_ms: int = 5500) -> ToastNotification:
        return self.show_toast("error", title, message, duration_ms=duration_ms)

    def _on_toast_closed(self, toast: object) -> None:
        if toast in self._toasts:
            self._toasts.remove(toast)  # type: ignore[arg-type]
        self._reposition_all()

    def _reposition_all(self) -> None:
        margin_right = 18
        bottom_offset = 18
        y_cursor = self._host.height() - bottom_offset
        for toast in reversed(self._toasts):
            toast.adjustSize()
            x = max(12, self._host.width() - toast.width() - margin_right)
            y = max(12, y_cursor - toast.height())
            toast.move(x, y)
            toast.raise_()
            y_cursor = y - 10
