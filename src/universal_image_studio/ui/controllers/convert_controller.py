"""Controller for the unified Convert & Compress workspace."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtWidgets import QFileDialog, QWidget

from universal_image_studio.codecs import EncodeOptions
from universal_image_studio.core.document import ImageDocument
from universal_image_studio.formats import FormatRegistry
from universal_image_studio.services import (
    CompressionEstimate,
    CompressionService,
    ConversionRequest,
    ConversionResult,
    ConversionService,
)
from universal_image_studio.storage import AppSettings
from universal_image_studio.ui.components import ModernModal, ToastAction, ToastManager
from universal_image_studio.ui.pages import ConvertCompressPage
from universal_image_studio.ui.utils import format_bytes, open_folder_in_explorer
from universal_image_studio.ui.widgets import ImageCanvas
from universal_image_studio.workers import TaskManager


class ConvertController(QObject):
    """Handles live size estimation, Before/After comparison, and single-file export."""

    view_image_requested = Signal(Path)
    status_message = Signal(str)

    def __init__(
        self,
        *,
        host: QWidget,
        page: ConvertCompressPage,
        canvas: ImageCanvas,
        registry: FormatRegistry,
        conversion_service: ConversionService,
        compression_service: CompressionService,
        task_manager: TaskManager,
        toast: ToastManager,
        get_settings: callable,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._host = host
        self._page = page
        self._canvas = canvas
        self._registry = registry
        self._conversion_service = conversion_service
        self._compression_service = compression_service
        self._task_manager = task_manager
        self._toast = toast
        self._get_settings = get_settings

        self._doc: ImageDocument | None = None
        self._last_exported_path: Path | None = None
        self._show_success_popups = True

        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.setInterval(220)
        self._debounce.timeout.connect(self.run_estimate)

        self._connect_signals()

    def _connect_signals(self) -> None:
        p = self._page
        p.estimate_requested.connect(self.run_estimate)
        p.browse_output_clicked.connect(self._browse_output_dir)
        p.export_clicked.connect(self.run_conversion)
        p.view_exported_clicked.connect(self._view_last_exported)
        p.open_output_folder_clicked.connect(self._open_last_exported_folder)
        p.split_slider.valueChanged.connect(lambda v: self._canvas.set_split_ratio(v / 100.0))
        for sig in (
            p.format_combo.currentIndexChanged,
            p.quality_slider.valueChanged,
            p.effort_slider.valueChanged,
            p.lossless_check.toggled,
            p.preserve_meta_check.toggled,
            p.preserve_alpha_check.toggled,
            p.preserve_anim_check.toggled,
        ):
            sig.connect(self._on_options_changed)

    def shutdown(self) -> None:
        self._debounce.stop()

    def sync_document(self, doc: ImageDocument) -> None:
        self._doc = doc
        p = self._page
        p.source_label.setText(
            f"{doc.source_path.name if doc.source_path else 'Untitled'}  ·  "
            f"{doc.format_name}  ·  {doc.resolution_text}"
        )
        if doc.source_path is not None:
            p.filename_edit.setPlaceholderText(doc.source_path.stem)
        self._canvas.set_pixels(doc.primary_pixels, reset_view=True)
        orig_bytes = doc.file_size_bytes or int(doc.primary_pixels.nbytes)
        p.original_size_label.setText(f"Original: {format_bytes(orig_bytes)}")
        p.estimated_size_label.setText("Estimated: —")
        p.savings_label.setText("Savings: —")
        p.progress_bar.setVisible(False)
        p.result_label.setVisible(False)
        p.result_label.setText("")
        p.success_card.setVisible(False)
        self.refresh_warnings()

    def current_options(self) -> EncodeOptions:
        p = self._page
        settings: AppSettings = self._get_settings()
        return EncodeOptions(
            quality=p.quality_slider.value(),
            lossless=p.lossless_check.isChecked(),
            effort=p.effort_slider.value(),
            preserve_metadata=p.preserve_meta_check.isChecked(),
            preserve_exif=p.preserve_meta_check.isChecked(),
            preserve_xmp=p.preserve_meta_check.isChecked(),
            preserve_icc=settings.preserve_icc and p.preserve_meta_check.isChecked(),
            preserve_alpha=p.preserve_alpha_check.isChecked(),
            preserve_animation=p.preserve_anim_check.isChecked(),
        )

    def refresh_warnings(self) -> None:
        if self._doc is None:
            self._page.warning_label.setText("")
            return
        fid = self._page.format_combo.currentData()
        if not fid:
            return
        warnings = self._conversion_service.analyze_warnings(
            self._doc, str(fid), self.current_options()
        )
        self._page.warning_label.setText("\n".join(f"• {w}" for w in warnings))

    def _on_options_changed(self, *_args) -> None:
        self.refresh_warnings()
        if self._doc is not None:
            self._debounce.start()

    def _browse_output_dir(self) -> None:
        start_dir = self._page.output_dir_edit.text() or (
            str(self._doc.source_path.parent) if self._doc and self._doc.source_path else str(Path.home())
        )
        folder = QFileDialog.getExistingDirectory(self._host, "Select Output Folder", start_dir)
        if folder:
            self._page.output_dir_edit.setText(folder)

    def run_estimate(self) -> None:
        if self._doc is None:
            return
        fid = str(self._page.format_combo.currentData() or "webp")
        self._page.preview_btn.setEnabled(False)
        self._page.estimated_size_label.setText("Estimated: ...")
        self._task_manager.submit(
            self._compression_service.estimate_and_preview,
            self._doc,
            fid,
            self.current_options(),
            on_finished=lambda est, orig=self._doc.primary_pixels: self._on_estimate_ready(orig, est),
            on_error=self._on_estimate_error,
        )

    def _on_estimate_ready(self, original_pixels, est: CompressionEstimate) -> None:
        p = self._page
        p.preview_btn.setEnabled(True)
        p.original_size_label.setText(f"Original: {format_bytes(est.original_bytes)}")
        p.estimated_size_label.setText(f"Estimated: {format_bytes(est.estimated_bytes)}")
        p.savings_label.setText(f"Savings: {est.savings_percent:.1f}%")
        p.warning_label.setText("\n".join(f"• {w}" for w in est.warnings))
        self._canvas.set_comparison(
            original_pixels,
            est.compressed_pixels,
            split_ratio=p.split_slider.value() / 100.0,
        )

    def _on_estimate_error(self, err: str) -> None:
        self._page.preview_btn.setEnabled(True)
        msg = err.splitlines()[0] if err else "Preview failed"
        self._page.warning_label.setText(f"Preview error: {msg}")

    def run_conversion(self) -> None:
        doc = self._doc
        if doc is None:
            ModernModal.info(self._host, "No Image Loaded", "Open an image before converting or compressing.")
            return
        target_fid = self._page.format_combo.currentData()
        if not target_fid:
            return
        spec = self._registry.get_spec(str(target_fid))
        allow_flatten = False
        if doc.is_animated and spec is not None and not spec.supports_animation:
            if not ModernModal.confirm(
                self._host,
                "Animated Source Image",
                f"This image has {doc.frame_count} animation frames, which {spec.display_name} does not support. Export only the first frame?",
                confirm_text="Export First Frame",
                cancel_text="Cancel",
            ):
                return
            allow_flatten = True

        out_dir_text = self._page.output_dir_edit.text().strip()
        out_name_text = self._page.filename_edit.text().strip()
        req = ConversionRequest(
            source_path=doc.source_path,
            target_format_id=str(target_fid),
            output_dir=Path(out_dir_text) if out_dir_text else None,
            output_filename=out_name_text or None,
            options=self.current_options(),
            allow_overwrite=self._page.overwrite_check.isChecked(),
            allow_animation_flatten=allow_flatten,
        )

        self._page.export_btn.setEnabled(False)
        self._page.progress_bar.setValue(0)
        self._page.progress_bar.setVisible(True)
        self._page.result_label.setText("Exporting...")
        self._page.result_label.setVisible(True)
        self._page.success_card.setVisible(False)

        self._task_manager.submit(
            self._conversion_service.convert_document,
            doc,
            req,
            pass_progress=True,
            on_progress=self._on_progress,
            on_finished=self._on_finished,
            on_error=self._on_error,
        )

    def _on_progress(self, pct: int, msg: str) -> None:
        self._page.progress_bar.setValue(pct)
        self._page.result_label.setText(msg)

    def _on_finished(self, result: ConversionResult) -> None:
        self._last_exported_path = result.output_path
        p = self._page
        p.export_btn.setEnabled(True)
        p.progress_bar.setValue(100)
        p.progress_bar.setVisible(False)
        p.result_label.setVisible(False)

        saved_pct = ""
        if result.source_size_bytes > 0:
            pct = (result.source_size_bytes - result.output_size_bytes) / result.source_size_bytes * 100.0
            saved_pct = f" ({pct:.1f}% smaller)" if pct >= 0 else f" ({abs(pct):.1f}% larger)"

        p.result_label.setText("")
        p.success_detail.setText(
            f"Saved {result.output_path.name}\n"
            f"Size: {format_bytes(result.output_size_bytes)}{saved_pct}\n"
            f"Folder: {result.output_path.parent}"
        )
        p.success_card.setVisible(True)
        self.status_message.emit(f"Exported to {result.output_path}")

        if self._show_success_popups:
            self._toast.success(
                "Export Successful",
                f"Created {result.output_path.name} · {format_bytes(result.output_size_bytes)}{saved_pct}",
                actions=[
                    ToastAction("View Image", self._view_last_exported, primary=True),
                    ToastAction("Open Folder", self._open_last_exported_folder),
                ],
                duration_ms=6500,
            )

    def _on_error(self, err: str) -> None:
        self._page.export_btn.setEnabled(True)
        self._page.progress_bar.setVisible(False)
        msg = err.splitlines()[0] if err else "Conversion failed"
        self._page.result_label.setText(f"Error: {msg}")
        self._page.result_label.setVisible(True)
        ModernModal.warning(self._host, "Export Failed", "Could not export image.", details=[("Error", msg)])

    def _view_last_exported(self) -> None:
        if self._last_exported_path is not None and self._last_exported_path.is_file():
            self.view_image_requested.emit(self._last_exported_path)

    def _open_last_exported_folder(self) -> None:
        if self._last_exported_path is not None:
            open_folder_in_explorer(self._last_exported_path.parent)
