"""Modern web-style frameless modal dialogs with dimmed backdrop, diff cards, and smooth fade-in."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtGui import QColor, QKeyEvent
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from universal_image_studio.ui.icons import make_icon
from universal_image_studio.ui.theme import ThemePalette, get_active_palette


def _badge_colors(kind: str, palette: ThemePalette) -> tuple[str, str, str]:
    mapping = {
        "info": ("info", palette.primary, "rgba(37, 99, 235, 0.14)" if palette.name == "light" else "rgba(59, 130, 246, 0.14)"),
        "confirm": ("save", palette.primary, "rgba(37, 99, 235, 0.14)" if palette.name == "light" else "rgba(59, 130, 246, 0.14)"),
        "success": ("check", palette.success, "rgba(5, 150, 105, 0.12)" if palette.name == "light" else "rgba(16, 185, 129, 0.14)"),
        "warning": ("warning", palette.warning, "rgba(217, 119, 6, 0.12)" if palette.name == "light" else "rgba(245, 158, 11, 0.14)"),
        "error": ("error", palette.danger, "rgba(220, 38, 38, 0.12)" if palette.name == "light" else "rgba(239, 68, 68, 0.14)"),
    }
    return mapping.get(kind, mapping["info"])


@dataclass(frozen=True, slots=True)
class ModalAction:
    """Action button configuration for ModernModal."""

    action_id: str
    label: str
    variant: str = "secondary"  # "secondary" | "primary" | "danger"
    is_default: bool = False


class _DimBackdrop(QWidget):
    """Translucent scrim layered over the parent window behind a modal."""

    def __init__(self, host: QWidget, is_light: bool = False) -> None:
        super().__init__(host)
        self.setObjectName("ModernModalBackdrop")
        scrim = "rgba(15, 23, 42, 0.38)" if is_light else "rgba(2, 6, 23, 0.62)"
        self.setStyleSheet(f"QWidget#ModernModalBackdrop {{ background-color: {scrim}; }}")
        self.setGeometry(host.rect())
        self.show()
        self.raise_()


class ModernModal(QDialog):
    """Modern web-inspired rounded modal dialog with structured details, diff pills, and footer bar."""

    def __init__(
        self,
        parent: QWidget | None,
        *,
        kind: str = "info",
        title: str,
        message: str = "",
        details: Sequence[tuple[str, str]] | None = None,
        changes: Sequence[tuple[str, str, str]] | None = None,
        actions: Sequence[ModalAction] | None = None,
        body_widget: QWidget | None = None,
        min_width: int = 460,
        max_width: int = 580,
    ) -> None:
        super().__init__(parent)
        self._clicked_action: str | None = None
        self._backdrop: _DimBackdrop | None = None
        self._fade_anim: QPropertyAnimation | None = None

        self.setWindowFlags(Qt.WindowType.Dialog | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setModal(True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 20, 20, 20)

        self.card = QFrame(self)
        self.card.setObjectName("ModernModalCard")
        self.card.setMinimumWidth(min_width)
        self.card.setMaximumWidth(max_width)

        palette = get_active_palette()
        self._is_light = palette.name == "light"

        shadow = QGraphicsDropShadowEffect(self.card)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 14)
        shadow.setColor(QColor(0, 0, 0, 48 if self._is_light else 140))
        self.card.setGraphicsEffect(shadow)

        card_layout = QVBoxLayout(self.card)
        card_layout.setContentsMargins(0, 0, 0, 0)
        card_layout.setSpacing(0)

        # Body container (header + message + optional details/changes)
        content_wrap = QWidget(self.card)
        content_layout = QVBoxLayout(content_wrap)
        content_layout.setContentsMargins(24, 22, 24, 20)
        content_layout.setSpacing(14)

        header = QHBoxLayout()
        header.setSpacing(14)

        icon_name, icon_fg, badge_bg = _badge_colors(kind, palette)
        badge = QLabel(content_wrap)
        badge.setFixedSize(40, 40)
        badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        badge.setPixmap(make_icon(icon_name, icon_fg, 20).pixmap(20, 20))
        badge.setStyleSheet(
            f"background-color: {badge_bg}; border-radius: 11px;"
        )

        title_col = QVBoxLayout()
        title_col.setSpacing(4)
        self.title_label = QLabel(title, content_wrap)
        self.title_label.setObjectName("ModernModalTitle")
        self.title_label.setWordWrap(True)
        title_col.addWidget(self.title_label)

        if message:
            self.message_label = QLabel(message, content_wrap)
            self.message_label.setObjectName("ModernModalBody")
            self.message_label.setWordWrap(True)
            title_col.addWidget(self.message_label)

        close_btn = QPushButton(content_wrap)
        close_btn.setObjectName("ModalCloseButton")
        close_btn.setFixedSize(28, 28)
        close_btn.setToolTip("Close (Esc)")
        close_btn.setIcon(make_icon("close", palette.text_secondary, 14))
        close_btn.clicked.connect(self.reject)

        header.addWidget(badge, 0, Qt.AlignmentFlag.AlignTop)
        header.addLayout(title_col, 1)
        header.addWidget(close_btn, 0, Qt.AlignmentFlag.AlignTop)
        content_layout.addLayout(header)

        if changes:
            content_layout.addWidget(self._build_changes_card(content_wrap, changes))

        if details:
            content_layout.addWidget(self._build_details_card(content_wrap, details))

        if body_widget is not None:
            body_widget.setParent(content_wrap)
            content_layout.addWidget(body_widget)

        card_layout.addWidget(content_wrap)

        # Separated footer strip
        footer_bar = QWidget(self.card)
        footer_bar.setObjectName("ModernModalFooter")
        footer = QHBoxLayout(footer_bar)
        footer.setContentsMargins(24, 14, 24, 14)
        footer.setSpacing(10)
        footer.addStretch(1)

        resolved_actions = list(actions or (ModalAction("ok", "Done", variant="primary", is_default=True),))
        for action in resolved_actions:
            btn = QPushButton(action.label, footer_bar)
            if action.variant == "primary":
                btn.setObjectName("PrimaryButton")
            elif action.variant == "danger":
                btn.setObjectName("DangerButton")
            else:
                btn.setObjectName("ModalActionButton")
            btn.setMinimumHeight(34)
            btn.setMinimumWidth(94)
            btn.setDefault(action.is_default)
            btn.clicked.connect(lambda _checked=False, aid=action.action_id: self._finish_with(aid))
            footer.addWidget(btn)

        card_layout.addWidget(footer_bar)
        outer.addWidget(self.card)

    def _build_changes_card(
        self, parent: QWidget, changes: Sequence[tuple[str, str, str]]
    ) -> QFrame:
        box = QFrame(parent)
        box.setObjectName("ModernModalDetails")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)

        for idx, (field_name, old_val, new_val) in enumerate(changes):
            if idx > 0:
                div = QFrame(box)
                div.setObjectName("ModernModalRowDivider")
                layout.addWidget(div)

            row = QHBoxLayout()
            row.setSpacing(8)
            k_lbl = QLabel(field_name, box)
            k_lbl.setObjectName("ModernModalDiffKey")
            k_lbl.setMinimumWidth(130)

            old_lbl = QLabel(old_val, box)
            old_lbl.setObjectName("ModernModalDiffOld")
            old_lbl.setWordWrap(True)

            arrow = QLabel("→", box)
            arrow.setObjectName("MutedLabel")
            arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)

            new_lbl = QLabel(new_val, box)
            new_lbl.setObjectName("ModernModalDiffNew")
            new_lbl.setWordWrap(True)

            row.addWidget(k_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
            row.addStretch(1)
            row.addWidget(old_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(arrow, 0, Qt.AlignmentFlag.AlignVCenter)
            row.addWidget(new_lbl, 0, Qt.AlignmentFlag.AlignVCenter)
            layout.addLayout(row)

        return box

    def _build_details_card(
        self, parent: QWidget, details: Sequence[tuple[str, str]]
    ) -> QFrame:
        box = QFrame(parent)
        box.setObjectName("ModernModalDetails")
        layout = QVBoxLayout(box)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)

        for idx, (key, val) in enumerate(details):
            if idx > 0:
                div = QFrame(box)
                div.setObjectName("ModernModalRowDivider")
                layout.addWidget(div)

            row = QHBoxLayout()
            row.setSpacing(12)
            k_lbl = QLabel(key, box)
            k_lbl.setObjectName("ModernModalDiffKey")
            k_lbl.setMinimumWidth(120)
            v_lbl = QLabel(val, box)
            v_lbl.setWordWrap(True)
            row.addWidget(k_lbl, 0, Qt.AlignmentFlag.AlignTop)
            row.addWidget(v_lbl, 1)
            layout.addLayout(row)

        return box

    @property
    def clicked_action(self) -> str | None:
        return self._clicked_action

    def _finish_with(self, action_id: str) -> None:
        self._clicked_action = action_id
        if action_id in ("cancel", "close", "no"):
            self.reject()
        else:
            self.accept()

    def _center_on_host(self) -> None:
        parent = self.parentWidget()
        if parent is None:
            return
        host = parent.window()
        self.adjustSize()
        geo = host.geometry()
        x = geo.x() + (geo.width() - self.width()) // 2
        y = geo.y() + (geo.height() - self.height()) // 2
        self.move(x, y)

    def exec(self) -> int:
        parent = self.parentWidget()
        if parent is not None and parent.window().isVisible():
            self._backdrop = _DimBackdrop(parent.window(), is_light=self._is_light)
        self._center_on_host()
        self.setWindowOpacity(0.0)
        anim = QPropertyAnimation(self, b"windowOpacity", self)
        anim.setDuration(140)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade_anim = anim
        anim.start()
        try:
            return super().exec()
        finally:
            self._remove_backdrop()

    def done(self, result: int) -> None:
        self._remove_backdrop()
        super().done(result)

    def _remove_backdrop(self) -> None:
        if self._backdrop is not None:
            self._backdrop.hide()
            self._backdrop.deleteLater()
            self._backdrop = None

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.reject()
            return
        super().keyPressEvent(event)

    @classmethod
    def confirm(
        cls,
        parent: QWidget | None,
        title: str,
        message: str = "",
        *,
        details: Sequence[tuple[str, str]] | None = None,
        changes: Sequence[tuple[str, str, str]] | None = None,
        confirm_text: str = "Confirm",
        cancel_text: str = "Cancel",
        danger: bool = False,
    ) -> bool:
        modal = cls(
            parent,
            kind="warning" if danger else "confirm",
            title=title,
            message=message,
            details=details,
            changes=changes,
            actions=(
                ModalAction("cancel", cancel_text, variant="secondary"),
                ModalAction(
                    "confirm",
                    confirm_text,
                    variant="danger" if danger else "primary",
                    is_default=True,
                ),
            ),
        )
        return modal.exec() == QDialog.DialogCode.Accepted and modal.clicked_action == "confirm"

    @classmethod
    def notify(
        cls,
        parent: QWidget | None,
        kind: str,
        title: str,
        message: str = "",
        *,
        details: Sequence[tuple[str, str]] | None = None,
        changes: Sequence[tuple[str, str, str]] | None = None,
        actions: Sequence[ModalAction] | None = None,
    ) -> str | None:
        modal = cls(
            parent,
            kind=kind,
            title=title,
            message=message,
            details=details,
            changes=changes,
            actions=actions,
        )
        modal.exec()
        return modal.clicked_action

    @classmethod
    def success(
        cls,
        parent: QWidget | None,
        title: str,
        message: str = "",
        *,
        details: Sequence[tuple[str, str]] | None = None,
        actions: Sequence[ModalAction] | None = None,
    ) -> str | None:
        return cls.notify(parent, "success", title, message, details=details, actions=actions)

    @classmethod
    def warning(
        cls,
        parent: QWidget | None,
        title: str,
        message: str = "",
        *,
        details: Sequence[tuple[str, str]] | None = None,
    ) -> None:
        cls.notify(parent, "warning", title, message, details=details)

    @classmethod
    def info(
        cls,
        parent: QWidget | None,
        title: str,
        message: str = "",
        *,
        details: Sequence[tuple[str, str]] | None = None,
    ) -> None:
        cls.notify(parent, "info", title, message, details=details)
