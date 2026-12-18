"""Unified Convert & Compress page combining format conversion, size estimation, and before/after preview."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .base_page import BasePage


class ConvertCompressPage(BasePage):
    """Streamlined single-image converter and compressor with live before/after comparison."""

    page_key = "convert"

    estimate_requested = Signal()
    browse_output_clicked = Signal()
    export_clicked = Signal()
    view_exported_clicked = Signal()
    open_output_folder_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "Convert & Compress",
            "Pick a format and quality, compare Before vs. After, and export with output validation.",
            parent,
        )

        body = QHBoxLayout()
        body.setSpacing(14)

        # Left: Before/After Preview + Size Comparison Bar
        left_card = self.make_card()
        left_layout = QVBoxLayout(left_card)
        left_layout.setContentsMargins(12, 12, 12, 12)
        left_layout.setSpacing(10)

        self.preview_host_layout = QVBoxLayout()
        self.preview_placeholder = QLabel(
            "Open an image to preview compression and compare Before / After.", left_card
        )
        self.preview_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview_placeholder.setObjectName("MutedLabel")
        self.preview_host_layout.addWidget(self.preview_placeholder)
        left_layout.addLayout(self.preview_host_layout, 1)

        split_row = QHBoxLayout()
        split_row.addWidget(QLabel("Before / After Split:", left_card))
        self.split_slider = QSlider(Qt.Orientation.Horizontal, left_card)
        self.split_slider.setRange(0, 100)
        self.split_slider.setValue(50)
        split_row.addWidget(self.split_slider, 1)
        left_layout.addLayout(split_row)

        metrics_frame = QFrame(left_card)
        metrics_frame.setObjectName("SubCard")
        metrics_row = QHBoxLayout(metrics_frame)
        metrics_row.setContentsMargins(12, 8, 12, 8)
        self.original_size_label = QLabel("Original: —", metrics_frame)
        self.estimated_size_label = QLabel("Estimated: —", metrics_frame)
        self.savings_label = QLabel("Savings: —", metrics_frame)
        self.savings_label.setObjectName("SectionTitle")
        metrics_row.addWidget(self.original_size_label)
        metrics_row.addStretch(1)
        metrics_row.addWidget(self.estimated_size_label)
        metrics_row.addStretch(1)
        metrics_row.addWidget(self.savings_label)
        left_layout.addWidget(metrics_frame)

        # Right: Clean Export Controls
        right_card = self.make_card()
        right_card.setMinimumWidth(330)
        right_card.setMaximumWidth(390)
        right_layout = QVBoxLayout(right_card)
        right_layout.setContentsMargins(16, 16, 16, 16)
        right_layout.setSpacing(10)

        self.source_label = QLabel("No image loaded", right_card)
        self.source_label.setObjectName("MutedLabel")
        self.source_label.setWordWrap(True)
        right_layout.addWidget(self.source_label)

        primary_form = QFormLayout()
        primary_form.setSpacing(10)

        self.format_combo = QComboBox(right_card)
        primary_form.addRow("Target Format:", self.format_combo)

        q_row = QHBoxLayout()
        self.quality_slider = QSlider(Qt.Orientation.Horizontal, right_card)
        self.quality_slider.setRange(1, 100)
        self.quality_slider.setValue(85)
        self.quality_val = QLabel("85", right_card)
        self.quality_val.setMinimumWidth(26)
        self.quality_slider.valueChanged.connect(lambda v: self.quality_val.setText(str(v)))
        q_row.addWidget(self.quality_slider, 1)
        q_row.addWidget(self.quality_val)
        primary_form.addRow("Quality:", q_row)

        self.lossless_check = QCheckBox("Lossless compression (if supported)", right_card)
        primary_form.addRow("", self.lossless_check)
        right_layout.addLayout(primary_form)

        # Collapsible More Options
        self.advanced_toggle_btn = QPushButton("More Options ▸", right_card)
        self.advanced_toggle_btn.setCheckable(True)
        self.advanced_toggle_btn.setObjectName("ToolButton")
        self.advanced_toggle_btn.toggled.connect(self._toggle_advanced)
        right_layout.addWidget(self.advanced_toggle_btn, 0, Qt.AlignmentFlag.AlignLeft)

        self.advanced_panel = QFrame(right_card)
        self.advanced_panel.setObjectName("SubCard")
        adv_form = QFormLayout(self.advanced_panel)
        adv_form.setContentsMargins(10, 10, 10, 10)
        adv_form.setSpacing(8)

        self.effort_slider = QSlider(Qt.Orientation.Horizontal, self.advanced_panel)
        self.effort_slider.setRange(0, 9)
        self.effort_slider.setValue(6)
        adv_form.addRow("Effort:", self.effort_slider)

        self.preserve_meta_check = QCheckBox("Preserve EXIF / XMP / ICC", self.advanced_panel)
        self.preserve_meta_check.setChecked(True)
        self.preserve_alpha_check = QCheckBox("Preserve transparency", self.advanced_panel)
        self.preserve_alpha_check.setChecked(True)
        self.preserve_anim_check = QCheckBox("Preserve animation", self.advanced_panel)
        self.preserve_anim_check.setChecked(True)
        self.overwrite_check = QCheckBox("Allow overwriting existing file", self.advanced_panel)
        adv_form.addRow("", self.preserve_meta_check)
        adv_form.addRow("", self.preserve_alpha_check)
        adv_form.addRow("", self.preserve_anim_check)
        adv_form.addRow("", self.overwrite_check)

        out_row = QHBoxLayout()
        self.output_dir_edit = QLineEdit(self.advanced_panel)
        self.output_dir_edit.setPlaceholderText("Same folder as source")
        self.browse_btn = QPushButton("...", self.advanced_panel)
        self.browse_btn.setFixedWidth(34)
        self.browse_btn.clicked.connect(self.browse_output_clicked)
        out_row.addWidget(self.output_dir_edit, 1)
        out_row.addWidget(self.browse_btn)
        adv_form.addRow("Folder:", out_row)

        self.filename_edit = QLineEdit(self.advanced_panel)
        self.filename_edit.setPlaceholderText("Auto filename")
        adv_form.addRow("Name:", self.filename_edit)

        self.advanced_panel.setVisible(False)
        right_layout.addWidget(self.advanced_panel)

        self.warning_label = QLabel("", right_card)
        self.warning_label.setObjectName("MutedLabel")
        self.warning_label.setWordWrap(True)
        right_layout.addWidget(self.warning_label)

        right_layout.addStretch(1)

        self.preview_btn = QPushButton("Refresh Preview && Size", right_card)
        self.preview_btn.clicked.connect(self.estimate_requested)
        self.export_btn = QPushButton("Export Image", right_card)
        self.export_btn.setObjectName("PrimaryButton")
        self.export_btn.clicked.connect(self.export_clicked)

        self.progress_bar = QProgressBar(right_card)
        self.progress_bar.setValue(0)
        self.progress_bar.setVisible(False)
        self.result_label = QLabel("", right_card)
        self.result_label.setObjectName("MutedLabel")
        self.result_label.setWordWrap(True)
        self.result_label.setVisible(False)

        self.success_card = QFrame(right_card)
        self.success_card.setObjectName("SuccessBanner")
        succ_layout = QVBoxLayout(self.success_card)
        succ_layout.setContentsMargins(10, 10, 10, 10)
        succ_layout.setSpacing(6)
        self.success_title = QLabel("Export Successful", self.success_card)
        self.success_title.setObjectName("SuccessTitle")
        self.success_detail = QLabel("", self.success_card)
        self.success_detail.setWordWrap(True)
        succ_btns = QHBoxLayout()
        self.view_exported_btn = QPushButton("View Image", self.success_card)
        self.view_exported_btn.clicked.connect(self.view_exported_clicked)
        self.open_folder_btn = QPushButton("Open Folder", self.success_card)
        self.open_folder_btn.clicked.connect(self.open_output_folder_clicked)
        succ_btns.addWidget(self.view_exported_btn)
        succ_btns.addWidget(self.open_folder_btn)
        succ_layout.addWidget(self.success_title)
        succ_layout.addWidget(self.success_detail)
        succ_layout.addLayout(succ_btns)
        self.success_card.setVisible(False)

        right_layout.addWidget(self.preview_btn)
        right_layout.addWidget(self.export_btn)
        right_layout.addWidget(self.progress_bar)
        right_layout.addWidget(self.result_label)
        right_layout.addWidget(self.success_card)

        body.addWidget(left_card, 1)
        body.addWidget(right_card)
        self.root_layout.addLayout(body, 1)

    def _toggle_advanced(self, checked: bool) -> None:
        self.advanced_panel.setVisible(checked)
        self.advanced_toggle_btn.setText("More Options ▾" if checked else "More Options ▸")
