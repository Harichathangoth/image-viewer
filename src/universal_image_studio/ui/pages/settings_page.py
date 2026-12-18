"""Clean application settings page with Save activation on changes and codec viewer."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from universal_image_studio.ui.icons import make_icon

from .base_page import BasePage


class SettingsPage(BasePage):
    """Focused user preferences, Windows Explorer integration, and on-demand codec viewer."""

    page_key = "settings"

    save_settings_clicked = Signal()
    reset_defaults_clicked = Signal()
    settings_modified = Signal()
    browse_default_output_clicked = Signal()
    theme_changed = Signal(str)
    register_open_with_clicked = Signal()
    unregister_open_with_clicked = Signal()
    show_codecs_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "Settings",
            "Configure appearance, export defaults, and Windows File Explorer integration.",
            parent,
        )
        self._signals_suppressed = False
        self._muted_icon_color = "#64748B"
        self._button_icon_color = "#F8FAFC"

        prefs_card = self.make_card()
        prefs_card.setMaximumWidth(640)
        form = QFormLayout(prefs_card)
        form.setContentsMargins(20, 20, 20, 20)
        form.setSpacing(12)

        self.theme_combo = QComboBox(prefs_card)
        self.theme_combo.addItems(["dark", "light"])
        self.theme_combo.currentTextChanged.connect(self._on_theme_combo_changed)
        form.addRow("Theme:", self.theme_combo)

        out_row = QHBoxLayout()
        self.default_output_edit = QLineEdit(prefs_card)
        self.default_output_edit.setPlaceholderText("Same folder as source image")
        browse_btn = QPushButton("Browse...", prefs_card)
        browse_btn.clicked.connect(self.browse_default_output_clicked)
        out_row.addWidget(self.default_output_edit, 1)
        out_row.addWidget(browse_btn)
        form.addRow("Default Export Folder:", out_row)

        q_row = QHBoxLayout()
        self.default_quality_slider = QSlider(Qt.Orientation.Horizontal, prefs_card)
        self.default_quality_slider.setRange(1, 100)
        self.default_quality_slider.setValue(85)
        self.default_quality_val = QLabel("85", prefs_card)
        self.default_quality_val.setMinimumWidth(28)
        self.default_quality_val.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.default_quality_slider.valueChanged.connect(
            lambda v: self.default_quality_val.setText(str(v))
        )
        q_row.addWidget(self.default_quality_slider, 1)
        q_row.addWidget(self.default_quality_val)
        form.addRow("Default Quality:", q_row)

        self.preserve_metadata_check = QCheckBox("Preserve EXIF / XMP metadata by default", prefs_card)
        self.preserve_metadata_check.setChecked(True)
        self.preserve_icc_check = QCheckBox("Preserve ICC color profiles by default", prefs_card)
        self.preserve_icc_check.setChecked(True)
        self.confirm_overwrite_check = QCheckBox("Warn before overwriting files", prefs_card)
        self.confirm_overwrite_check.setChecked(True)
        form.addRow("", self.preserve_metadata_check)
        form.addRow("", self.preserve_icc_check)
        form.addRow("", self.confirm_overwrite_check)

        shell_row = QHBoxLayout()
        self.register_open_with_btn = QPushButton("Register in Windows 'Open with'", prefs_card)
        self.register_open_with_btn.clicked.connect(self.register_open_with_clicked)
        self.unregister_open_with_btn = QPushButton("Unregister", prefs_card)
        self.unregister_open_with_btn.clicked.connect(self.unregister_open_with_clicked)
        shell_row.addWidget(self.register_open_with_btn)
        shell_row.addWidget(self.unregister_open_with_btn)
        form.addRow("Windows Explorer:", shell_row)

        self.shell_status_label = QLabel("", prefs_card)
        self.shell_status_label.setObjectName("MutedLabel")
        self.shell_status_label.setWordWrap(True)
        form.addRow("", self.shell_status_label)

        actions_row = QHBoxLayout()
        self.save_btn = QPushButton("Save Settings", prefs_card)
        self.save_btn.setObjectName("PrimaryButton")
        self.save_btn.setIcon(make_icon("save", "#FFFFFF", 15))
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self.save_settings_clicked)
        self.reset_defaults_btn = QPushButton("Reset to Defaults", prefs_card)
        self.reset_defaults_btn.setIcon(make_icon("rotate", self._button_icon_color, 15))
        self.reset_defaults_btn.setEnabled(False)
        self.reset_defaults_btn.clicked.connect(self.reset_defaults_clicked)
        self.codecs_btn = QPushButton("View Supported Formats...", prefs_card)
        self.codecs_btn.clicked.connect(self.show_codecs_clicked)
        actions_row.addWidget(self.save_btn)
        actions_row.addWidget(self.reset_defaults_btn)
        actions_row.addWidget(self.codecs_btn)
        actions_row.addStretch(1)
        form.addRow("", actions_row)

        container = QVBoxLayout()
        container.addWidget(prefs_card)
        container.addStretch(1)
        self.root_layout.addLayout(container, 1)

        for sig in (
            self.theme_combo.currentTextChanged,
            self.default_output_edit.textChanged,
            self.default_quality_slider.valueChanged,
            self.preserve_metadata_check.toggled,
            self.preserve_icc_check.toggled,
            self.confirm_overwrite_check.toggled,
        ):
            sig.connect(self._emit_modified)

    def _on_theme_combo_changed(self, value: str) -> None:
        if not self._signals_suppressed:
            self.theme_changed.emit(value)

    def _emit_modified(self, *_args) -> None:
        if not self._signals_suppressed:
            self.settings_modified.emit()

    def set_save_enabled(self, enabled: bool) -> None:
        self.save_btn.setEnabled(enabled)
        self.save_btn.setIcon(make_icon("save", "#FFFFFF" if enabled else self._muted_icon_color, 15))

    def set_reset_enabled(self, enabled: bool) -> None:
        self.reset_defaults_btn.setEnabled(enabled)
        self.reset_defaults_btn.setIcon(
            make_icon("rotate", self._button_icon_color if enabled else self._muted_icon_color, 15)
        )

    def refresh_icons(self, muted_color: str, button_color: str | None = None) -> None:
        self._muted_icon_color = muted_color
        if button_color:
            self._button_icon_color = button_color
        self.save_btn.setIcon(
            make_icon("save", "#FFFFFF" if self.save_btn.isEnabled() else self._muted_icon_color, 15)
        )
        self.reset_defaults_btn.setIcon(
            make_icon(
                "rotate",
                self._button_icon_color if self.reset_defaults_btn.isEnabled() else self._muted_icon_color,
                15,
            )
        )

    def suppress_change_signals(self, suppressed: bool) -> None:
        self._signals_suppressed = suppressed
