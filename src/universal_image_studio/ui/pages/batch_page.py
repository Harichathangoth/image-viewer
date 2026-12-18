"""Batch image converter page."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QSlider,
    QTableWidget,
    QTableWidgetItem,
    QWidget,
)

from .base_page import BasePage


class BatchPage(BasePage):
    """Multi-file batch converter queue with cancellation, conflict policy, and summary."""

    page_key = "batch"

    add_files_clicked = Signal()
    add_folder_clicked = Signal()
    clear_queue_clicked = Signal()
    browse_output_clicked = Signal()
    start_batch_clicked = Signal()
    cancel_batch_clicked = Signal()
    view_image_requested = Signal(Path)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "Batch Converter",
            "Process multiple images asynchronously with per-file progress, cancellation, and error isolation.",
            parent,
        )

        self.add_files_btn = QPushButton("Add Files", self)
        self.add_files_btn.setObjectName("PrimaryButton")
        self.add_files_btn.clicked.connect(self.add_files_clicked)

        self.add_folder_btn = QPushButton("Add Folder", self)
        self.add_folder_btn.clicked.connect(self.add_folder_clicked)

        self.view_selected_btn = QPushButton("View Image", self)
        self.view_selected_btn.setEnabled(False)
        self.view_selected_btn.clicked.connect(self._emit_selected_view)

        self.clear_btn = QPushButton("Clear", self)
        self.clear_btn.clicked.connect(self.clear_queue_clicked)

        self.header_actions.addWidget(self.add_files_btn)
        self.header_actions.addWidget(self.add_folder_btn)
        self.header_actions.addWidget(self.view_selected_btn)
        self.header_actions.addWidget(self.clear_btn)

        controls_card = self.make_card()
        ctrl_layout = QHBoxLayout(controls_card)
        ctrl_layout.setContentsMargins(14, 12, 14, 12)
        ctrl_layout.setSpacing(12)

        ctrl_layout.addWidget(QLabel("Target:", controls_card))
        self.format_combo = QComboBox(controls_card)
        ctrl_layout.addWidget(self.format_combo)

        ctrl_layout.addWidget(QLabel("Quality:", controls_card))
        self.quality_slider = QSlider(Qt.Orientation.Horizontal, controls_card)
        self.quality_slider.setRange(1, 100)
        self.quality_slider.setValue(85)
        self.quality_slider.setMaximumWidth(130)
        self.quality_label = QLabel("85", controls_card)
        self.quality_slider.valueChanged.connect(lambda v: self.quality_label.setText(str(v)))
        ctrl_layout.addWidget(self.quality_slider)
        ctrl_layout.addWidget(self.quality_label)

        self.preserve_meta_check = QCheckBox("Metadata", controls_card)
        self.preserve_meta_check.setChecked(True)
        ctrl_layout.addWidget(self.preserve_meta_check)

        self.conflict_combo = QComboBox(controls_card)
        self.conflict_combo.addItems(["Auto-rename", "Skip existing", "Overwrite"])
        ctrl_layout.addWidget(self.conflict_combo)

        self.output_dir_edit = QLineEdit(controls_card)
        self.output_dir_edit.setPlaceholderText("Output directory...")
        self.browse_btn = QPushButton("Output...", controls_card)
        self.browse_btn.clicked.connect(self.browse_output_clicked)
        ctrl_layout.addWidget(self.output_dir_edit, 1)
        ctrl_layout.addWidget(self.browse_btn)

        self.start_btn = QPushButton("Start Batch", controls_card)
        self.start_btn.setObjectName("PrimaryButton")
        self.start_btn.clicked.connect(self.start_batch_clicked)
        self.cancel_btn = QPushButton("Cancel", controls_card)
        self.cancel_btn.setObjectName("DangerButton")
        self.cancel_btn.setEnabled(False)
        self.cancel_btn.clicked.connect(self.cancel_batch_clicked)
        ctrl_layout.addWidget(self.start_btn)
        ctrl_layout.addWidget(self.cancel_btn)

        self.root_layout.addWidget(controls_card)

        self.queue_table = QTableWidget(0, 5, self)
        self.queue_table.setHorizontalHeaderLabels(
            ["File", "Source Format", "Status", "Output Size", "Message"]
        )
        self.queue_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.queue_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.queue_table.setAlternatingRowColors(True)
        self.queue_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.queue_table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.queue_table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.queue_table.itemSelectionChanged.connect(self._on_selection_changed)
        self.queue_table.itemDoubleClicked.connect(self._on_item_double_clicked)
        self.root_layout.addWidget(self.queue_table, 1)

        footer_card = self.make_card()
        footer_layout = QHBoxLayout(footer_card)
        footer_layout.setContentsMargins(14, 10, 14, 10)
        self.overall_progress = QProgressBar(footer_card)
        self.summary_label = QLabel("Queue is empty.", footer_card)
        self.summary_label.setObjectName("MutedLabel")
        footer_layout.addWidget(self.overall_progress, 1)
        footer_layout.addWidget(self.summary_label)
        self.root_layout.addWidget(footer_card)

    def _on_selection_changed(self) -> None:
        self.view_selected_btn.setEnabled(self.queue_table.currentRow() >= 0)

    def _on_item_double_clicked(self, item: QTableWidgetItem) -> None:
        self._emit_row_view(item.row())

    def _emit_selected_view(self) -> None:
        row = self.queue_table.currentRow()
        if row >= 0:
            self._emit_row_view(row)

    def _emit_row_view(self, row: int) -> None:
        file_item = self.queue_table.item(row, 0)
        if file_item is None:
            return
        # Prefer viewing converted output if available on disk, otherwise source file
        out_raw = file_item.data(Qt.ItemDataRole.UserRole + 1)
        src_raw = file_item.data(Qt.ItemDataRole.UserRole)
        target = Path(out_raw) if out_raw and Path(out_raw).is_file() else (Path(src_raw) if src_raw else None)
        if target is not None and target.is_file():
            self.view_image_requested.emit(target)
