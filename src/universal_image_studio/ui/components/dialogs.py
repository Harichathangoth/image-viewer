"""Specialized modern modal dialogs for image details and verified codecs."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from universal_image_studio.core.document import ImageDocument
from universal_image_studio.formats.registry import FormatRegistry
from universal_image_studio.ui.utils import format_bytes

from .modern_modal import ModalAction, ModernModal


def show_image_details_modal(parent: QWidget, doc: ImageDocument | None) -> None:
    """Open a clean ModernModal displaying decoded image dimensions, format, color, and ICC details."""
    if doc is None:
        ModernModal.info(parent, "Image Details", "Open an image to inspect its resolution, color space, and codec details.")
        return

    rows = [
        ("File", doc.source_path.name if doc.source_path else "Untitled"),
        ("Folder", str(doc.source_path.parent) if doc.source_path else "—"),
        ("Format", f"{doc.format_name} ({doc.format_id.upper()})"),
        ("Resolution", doc.resolution_text),
        ("File Size", format_bytes(doc.file_size_bytes)),
        ("Color", doc.color.summary),
        ("Transparency", "Yes (Alpha)" if doc.color.has_alpha else "Opaque"),
        ("Frames", f"{doc.frame_count} (Animated)" if doc.is_animated else "1 (Static)"),
        ("ICC Profile", doc.color.icc_description or ("Embedded" if doc.color.icc_profile else "None")),
        ("Decoder", doc.decoder_name or "—"),
    ]
    ModernModal.notify(
        parent,
        "info",
        "Image Details",
        "",
        details=rows,
        actions=(ModalAction("close", "Close", variant="primary", is_default=True),),
    )


class SupportedCodecsDialog(QDialog):
    """Searchable modern modal table listing verified decode/encode backends."""

    def __init__(self, registry: FormatRegistry, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Verified Supported Formats & Codecs")
        self.resize(780, 520)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 18, 18, 18)
        root.setSpacing(12)

        header = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Verified Supported Formats & Codecs", self)
        title.setObjectName("ModernModalTitle")
        diags = registry.get_diagnostics()
        dec_n = sum(1 for d in diags if d.can_decode)
        enc_n = sum(1 for d in diags if d.can_encode)
        sub = QLabel(f"{dec_n} decode formats · {enc_n} encode formats verified active", self)
        sub.setObjectName("MutedLabel")
        title_col.addWidget(title)
        title_col.addWidget(sub)

        self.search_input = QLineEdit(self)
        self.search_input.setPlaceholderText("Filter formats or extensions...")
        self.search_input.setMaximumWidth(240)
        self.search_input.textChanged.connect(self._apply_filter)

        header.addLayout(title_col, 1)
        header.addWidget(self.search_input)
        root.addLayout(header)

        table_card = QFrame(self)
        table_card.setObjectName("Card")
        t_layout = QVBoxLayout(table_card)
        t_layout.setContentsMargins(10, 10, 10, 10)

        self.table = QTableWidget(len(diags), 5, table_card)
        self.table.setHorizontalHeaderLabels(["Format", "Extensions", "Decode", "Encode", "Backend"])
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)

        for row, diag in enumerate(diags):
            backends: list[str] = []
            if diag.decoders:
                backends.append(f"R: {diag.decoders[0].backend_name} ({diag.decoders[0].backend_version})")
            if diag.encoders:
                backends.append(f"W: {diag.encoders[0].backend_name}")
            self.table.setItem(row, 0, QTableWidgetItem(diag.spec.display_name))
            self.table.setItem(row, 1, QTableWidgetItem(", ".join(diag.spec.extensions)))
            self.table.setItem(row, 2, QTableWidgetItem("Yes" if diag.can_decode else "No"))
            self.table.setItem(row, 3, QTableWidgetItem("Yes" if diag.can_encode else "No"))
            self.table.setItem(row, 4, QTableWidgetItem(" | ".join(backends) or "Unavailable"))

        t_layout.addWidget(self.table)
        root.addWidget(table_card, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        close_btn = QPushButton("Close", self)
        close_btn.setObjectName("PrimaryButton")
        close_btn.clicked.connect(self.accept)
        footer.addWidget(close_btn)
        root.addLayout(footer)

    def _apply_filter(self, text: str) -> None:
        needle = text.strip().lower()
        for row in range(self.table.rowCount()):
            parts: list[str] = []
            for col in range(self.table.columnCount()):
                item = self.table.item(row, col)
                if item is not None:
                    parts.append(item.text())
            row_text = " ".join(parts).lower()
            self.table.setRowHidden(row, bool(needle) and needle not in row_text)
