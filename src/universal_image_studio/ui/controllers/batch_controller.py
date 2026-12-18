"""Controller for the Batch Converter workspace."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtWidgets import QFileDialog, QTableWidgetItem, QWidget

from universal_image_studio.codecs import EncodeOptions
from universal_image_studio.formats import FormatDetector
from universal_image_studio.services import BatchService, BatchSummary, ViewerService
from universal_image_studio.ui.components import ModernModal, ToastAction, ToastManager
from universal_image_studio.ui.pages import BatchPage
from universal_image_studio.ui.utils import open_folder_in_explorer
from universal_image_studio.workers import CancellationToken, TaskManager


class _BatchSignalRelay(QObject):
    item_updated = Signal(int, str, str, int)


class BatchController(QObject):
    """Manages batch queue items, asynchronous execution, cancellation, and toast summaries."""

    view_image_requested = Signal(Path)
    status_message = Signal(str)

    def __init__(
        self,
        *,
        host: QWidget,
        page: BatchPage,
        batch_service: BatchService,
        viewer_service: ViewerService,
        task_manager: TaskManager,
        toast: ToastManager,
        get_current_folder: callable,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._host = host
        self._page = page
        self._batch_service = batch_service
        self._viewer_service = viewer_service
        self._task_manager = task_manager
        self._toast = toast
        self._get_current_folder = get_current_folder

        self._files: list[Path] = []
        self._token: CancellationToken | None = None
        self._last_output_dir: Path | None = None
        self._show_success_popups = True
        self._relay = _BatchSignalRelay(self)

        self._connect_signals()

    def _connect_signals(self) -> None:
        p = self._page
        p.add_files_clicked.connect(self._add_files_dialog)
        p.add_folder_clicked.connect(self._add_folder_dialog)
        p.clear_queue_clicked.connect(self.clear_queue)
        p.browse_output_clicked.connect(self._browse_output_dir)
        p.start_batch_clicked.connect(self.start_batch)
        p.cancel_batch_clicked.connect(self.cancel_batch)
        p.view_image_requested.connect(self.view_image_requested)
        self._relay.item_updated.connect(self._on_item_updated)

    def shutdown(self) -> None:
        if self._token is not None:
            self._token.cancel()

    def add_files(self, paths: list[Path]) -> None:
        existing = set(self._files)
        for p in paths:
            p = Path(p)
            if p.is_file() and p not in existing:
                self._files.append(p)
                existing.add(p)
                row = self._page.queue_table.rowCount()
                self._page.queue_table.insertRow(row)
                det = FormatDetector.detect(p)
                file_item = QTableWidgetItem(p.name)
                file_item.setData(Qt.ItemDataRole.UserRole, str(p))
                file_item.setToolTip("Double-click to view image")
                self._page.queue_table.setItem(row, 0, file_item)
                self._page.queue_table.setItem(row, 1, QTableWidgetItem(det.format_id.upper()))
                self._page.queue_table.setItem(row, 2, QTableWidgetItem("Queued"))
                self._page.queue_table.setItem(row, 3, QTableWidgetItem("—"))
                self._page.queue_table.setItem(row, 4, QTableWidgetItem(str(p)))
        self._page.summary_label.setText(f"{len(self._files)} files queued.")

    def clear_queue(self) -> None:
        self._files.clear()
        self._page.queue_table.setRowCount(0)
        self._page.overall_progress.setValue(0)
        self._page.summary_label.setText("Queue is empty.")

    def start_batch(self) -> None:
        if not self._files:
            ModernModal.info(self._host, "Empty Queue", "Add files or a folder to the batch queue first.")
            return
        out_text = self._page.output_dir_edit.text().strip()
        out_dir = Path(out_text) if out_text else self._files[0].parent / "Batch Output"
        self._page.output_dir_edit.setText(str(out_dir))
        self._last_output_dir = out_dir

        target_fid = str(self._page.format_combo.currentData() or "webp")
        policy_map = {"Auto-rename": "rename", "Skip existing": "skip", "Overwrite": "overwrite"}
        policy = policy_map.get(self._page.conflict_combo.currentText(), "rename")
        opts = EncodeOptions(
            quality=self._page.quality_slider.value(),
            preserve_metadata=self._page.preserve_meta_check.isChecked(),
        )

        self._token = CancellationToken()
        self._page.start_btn.setEnabled(False)
        self._page.cancel_btn.setEnabled(True)
        self._page.overall_progress.setValue(0)
        self._page.summary_label.setText("Running batch conversion...")

        self._task_manager.submit(
            self._batch_service.run_batch,
            list(self._files),
            target_fid,
            out_dir,
            options=opts,
            conflict_policy=policy,
            token=self._token,
            pass_progress=True,
            item_cb=lambda idx, status, msg, size: self._relay.item_updated.emit(idx, status, msg, size),
            on_progress=self._on_progress,
            on_finished=self._on_finished,
            on_error=self._on_error,
        )

    def cancel_batch(self) -> None:
        if self._token is not None:
            self._token.cancel()
            self._page.summary_label.setText("Cancelling batch...")

    def _add_files_dialog(self) -> None:
        start_dir = str(self._get_current_folder() or Path.home())
        paths, _ = QFileDialog.getOpenFileNames(self._host, "Select Images for Batch Conversion", start_dir)
        if paths:
            self.add_files([Path(p) for p in paths])

    def _add_folder_dialog(self) -> None:
        start_dir = str(self._get_current_folder() or Path.home())
        folder = QFileDialog.getExistingDirectory(self._host, "Add Folder to Batch Queue", start_dir)
        if folder:
            self.add_files(self._viewer_service.list_folder_images(Path(folder)))

    def _browse_output_dir(self) -> None:
        start_dir = self._page.output_dir_edit.text() or str(self._get_current_folder() or Path.home())
        folder = QFileDialog.getExistingDirectory(self._host, "Select Batch Output Directory", start_dir)
        if folder:
            self._page.output_dir_edit.setText(folder)

    def _on_item_updated(self, row: int, status: str, msg: str, output_size: int) -> None:
        table = self._page.queue_table
        if 0 <= row < table.rowCount():
            table.setItem(row, 2, QTableWidgetItem(status))
            table.setItem(row, 3, QTableWidgetItem(f"{output_size:,} B" if output_size > 0 else "—"))
            table.setItem(row, 4, QTableWidgetItem(msg))

    def _on_progress(self, pct: int, msg: str) -> None:
        self._page.overall_progress.setValue(pct)
        self._page.summary_label.setText(msg)

    def _on_finished(self, summary: BatchSummary) -> None:
        self._page.start_btn.setEnabled(True)
        self._page.cancel_btn.setEnabled(False)
        self._page.overall_progress.setValue(100)
        self._page.summary_label.setText(summary.summary_text)
        for item in summary.items:
            if item.output_path is not None and 0 <= item.index < self._page.queue_table.rowCount():
                cell = self._page.queue_table.item(item.index, 0)
                if cell is not None:
                    cell.setData(Qt.ItemDataRole.UserRole + 1, str(item.output_path))
        self.status_message.emit(summary.summary_text)

        if self._show_success_popups:
            out_dir = self._last_output_dir
            actions = (
                [ToastAction("Open Output Folder", lambda d=out_dir: open_folder_in_explorer(d), primary=True)]
                if out_dir is not None
                else []
            )
            toast_fn = self._toast.warning if summary.failed else self._toast.success
            toast_fn(
                "Batch Complete",
                f"{summary.succeeded} created · {summary.failed} failed · {summary.skipped} skipped.",
                actions=actions,
                duration_ms=6500,
            )

    def _on_error(self, err: str) -> None:
        self._page.start_btn.setEnabled(True)
        self._page.cancel_btn.setEnabled(False)
        msg = err.splitlines()[0] if err else "Batch error"
        self._page.summary_label.setText(f"Batch error: {msg}")
        self._toast.error("Batch Failed", msg)
