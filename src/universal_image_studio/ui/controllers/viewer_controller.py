"""Controller for the Viewer workspace: loading, folder navigation, animations, and Quick View."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import QFileDialog, QWidget

from universal_image_studio.codecs import CodecRuntimeEnvironment
from universal_image_studio.core.document import ImageDocument
from universal_image_studio.engines import AnimationEngine, EditOperations, PixelEngine
from universal_image_studio.services import ViewerService
from universal_image_studio.ui.components import ModernModal, ToastAction, ToastManager, show_image_details_modal
from universal_image_studio.ui.pages import ViewerPage
from universal_image_studio.ui.utils import format_bytes, open_folder_in_explorer
from universal_image_studio.ui.widgets import ImageCanvas, ThumbnailStrip
from universal_image_studio.version import APP_NAME
from universal_image_studio.workers import CancellationToken, TaskManager

logger = logging.getLogger(__name__)


class ViewerController(QObject):
    """Encapsulates image loading, folder browsing, animation playback, and Quick Viewer mode."""

    document_loaded = Signal(object)  # ImageDocument
    folder_files_changed = Signal()
    viewer_only_changed = Signal(bool)
    navigate_requested = Signal(str)
    convert_requested = Signal()
    status_message = Signal(str)
    window_title_changed = Signal(str)

    def __init__(
        self,
        *,
        host: QWidget,
        page: ViewerPage,
        canvas: ImageCanvas,
        thumbnail_strip: ThumbnailStrip,
        viewer_service: ViewerService,
        task_manager: TaskManager,
        codec_env: CodecRuntimeEnvironment,
        toast: ToastManager,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._host = host
        self._page = page
        self._canvas = canvas
        self._strip = thumbnail_strip
        self._viewer_service = viewer_service
        self._task_manager = task_manager
        self._codec_env = codec_env
        self._toast = toast

        self._current_doc: ImageDocument | None = None
        self._current_folder: Path | None = None
        self._current_folder_files: list[Path] = []
        self._total_folder_files_count: int = 0
        self._pending_folder_sync: Path | None = None
        self._viewer_only_mode = False
        self._load_token: CancellationToken | None = None

        self._folder_sync_timer = QTimer(self)
        self._folder_sync_timer.setSingleShot(True)
        self._folder_sync_timer.setInterval(80)
        self._folder_sync_timer.timeout.connect(self._on_deferred_folder_sync)

        self._anim_frame_idx = 0
        self._anim_loop_done = 0
        self._anim_playing = False
        self._anim_timer = QTimer(self)
        self._anim_timer.setSingleShot(True)
        self._anim_timer.timeout.connect(self._advance_animation_frame)

        self._connect_signals()

    @property
    def current_document(self) -> ImageDocument | None:
        return self._current_doc

    @property
    def current_folder(self) -> Path | None:
        return self._current_folder

    @property
    def current_folder_files(self) -> list[Path]:
        return self._current_folder_files

    @property
    def total_folder_files_count(self) -> int:
        return self._total_folder_files_count

    @property
    def is_viewer_only_mode(self) -> bool:
        return self._viewer_only_mode

    def _connect_signals(self) -> None:
        self._canvas.zoom_changed.connect(self._on_zoom_changed)
        self._canvas.file_dropped.connect(self.open_image_path)
        self._canvas.prev_requested.connect(self.navigate_prev)
        self._canvas.next_requested.connect(self.navigate_next)
        self._canvas.rotate_requested.connect(self.quick_rotate)

        self._page.open_file_clicked.connect(self.prompt_open_file)
        self._page.prev_image_clicked.connect(self.navigate_prev)
        self._page.next_image_clicked.connect(self.navigate_next)
        self._page.play_pause_clicked.connect(self.toggle_animation_playback)
        self._page.extract_frames_clicked.connect(self.extract_animation_frames)
        self._page.zoom_in_clicked.connect(self._canvas.zoom_in)
        self._page.zoom_out_clicked.connect(self._canvas.zoom_out)
        self._page.zoom_fit_clicked.connect(self._canvas.fit_to_screen)
        self._page.zoom_actual_clicked.connect(self._canvas.actual_size)
        self._page.rotate_quick_clicked.connect(self.quick_rotate)
        self._page.info_clicked.connect(self.show_image_info)
        self._page.convert_image_clicked.connect(self.convert_requested)
        self._page.open_in_studio_clicked.connect(lambda: self.set_viewer_only_mode(False))
        self._page.frame_slider.valueChanged.connect(self._show_animation_frame)

        self._strip.file_activated.connect(self.open_image_path)
        self._strip.thumbnails_needed.connect(self._queue_thumbnails)
        self._strip.filter_changed.connect(self._on_folder_filter_changed)

    def shutdown(self) -> None:
        self._anim_timer.stop()
        self._folder_sync_timer.stop()
        if self._load_token is not None:
            self._load_token.cancel()

    def set_viewer_only_mode(self, enabled: bool) -> None:
        self._viewer_only_mode = bool(enabled)
        if enabled:
            self.navigate_requested.emit("viewer")
        self._page.set_compact_mode(enabled)
        self.viewer_only_changed.emit(self._viewer_only_mode)
        if not enabled and self._pending_folder_sync is not None:
            pending = self._pending_folder_sync
            self._pending_folder_sync = None
            self.open_folder(pending.parent, select_file=pending)

    def prompt_open_file(self) -> None:
        path_str, _ = QFileDialog.getOpenFileName(
            self._host,
            "Open Image",
            str(self._current_folder or Path.home()),
            "All Supported Images (*.*)",
        )
        if path_str:
            self.open_image_path(Path(path_str))

    def prompt_open_folder(self) -> None:
        folder_str = QFileDialog.getExistingDirectory(
            self._host,
            "Open Folder",
            str(self._current_folder or Path.home()),
        )
        if folder_str:
            self.open_folder(Path(folder_str))

    def open_folder(self, folder: Path, select_file: Path | None = None) -> None:
        self._current_folder = folder
        query = self._strip.filter_input.text().strip()
        all_files = self._viewer_service.list_folder_images(folder)
        self._total_folder_files_count = len(all_files)
        files = (
            [p for p in all_files if query.lower() in p.name.lower()]
            if query
            else all_files
        )
        self._current_folder_files = files
        self._strip.set_folder_files(
            files,
            current=select_file,
            folder_name=folder.name,
            total_count=self._total_folder_files_count,
        )
        self.folder_files_changed.emit()
        self._canvas.set_navigation_available(len(files) > 1)
        if select_file is None and files:
            self.open_image_path(files[0], refresh_folder=False)

    def open_image_path(
        self,
        path: Path,
        *,
        refresh_folder: bool = True,
        defer_folder_scan: bool = False,
    ) -> None:
        path = Path(path)
        if self._load_token is not None:
            self._load_token.cancel()
        token = CancellationToken()
        self._load_token = token

        self.status_message.emit(f"Loading {path.name}...")
        self.navigate_requested.emit("viewer")

        if defer_folder_scan and path.parent.is_dir():
            self._pending_folder_sync = path
        elif refresh_folder and path.parent.is_dir() and path.parent != self._current_folder:
            self.open_folder(path.parent, select_file=path)
        elif path in self._current_folder_files:
            self._strip.select_path(path)

        self._task_manager.submit(
            self._viewer_service.load_image,
            path,
            token=token,
            on_finished=self._on_image_loaded,
            on_error=lambda err, p=path: self._on_image_load_error(p, err),
        )

    def handle_external_open_request(self, raw_path: str, viewer_only: bool = True) -> None:
        if not raw_path:
            return
        target = Path(raw_path)
        if target.is_file():
            self.set_viewer_only_mode(viewer_only)
            self.open_image_path(target, defer_folder_scan=True)
        elif target.is_dir():
            self.set_viewer_only_mode(False)
            self.open_folder(target)

    def navigate_prev(self) -> None:
        self._step_folder(-1)

    def navigate_next(self) -> None:
        self._step_folder(1)

    def _step_folder(self, delta: int) -> None:
        if not self._current_folder_files or self._current_doc is None or not self._current_doc.source_path:
            return
        try:
            idx = self._current_folder_files.index(self._current_doc.source_path)
        except ValueError:
            return
        target_idx = (idx + delta) % len(self._current_folder_files)
        self.open_image_path(self._current_folder_files[target_idx], refresh_folder=False)

    def quick_rotate(self) -> None:
        if self._current_doc is None:
            return
        rotated = PixelEngine.apply(self._current_doc, EditOperations(rotate_degrees=90))
        self._current_doc = rotated
        self._canvas.set_pixels(rotated.primary_pixels, reset_view=True)
        self._update_titles(rotated)

    def copy_to_clipboard(self) -> None:
        if self._canvas.copy_to_clipboard():
            self.status_message.emit("Copied image to clipboard.")
            self._toast.info("Copied", "Image copied to system clipboard.")

    def show_image_info(self) -> None:
        show_image_details_modal(self._host, self._current_doc)

    # --- Internal loading / thumbnails / animation ---

    def _queue_thumbnails(self, paths: list[Path]) -> None:
        for file_path in paths:
            self._task_manager.submit(
                self._viewer_service.generate_thumbnail_qimage,
                file_path,
                on_finished=lambda qimg, p=file_path: self._on_thumbnail_ready(p, qimg),
            )

    def _on_thumbnail_ready(self, path: Path, qimg: QImage) -> None:
        if not qimg.isNull():
            self._strip.set_thumbnail(path, QPixmap.fromImage(qimg))

    def _on_image_loaded(self, doc: ImageDocument) -> None:
        self._current_doc = doc
        self._canvas.set_pixels(doc.primary_pixels, reset_view=True)
        self._update_titles(doc)
        self._sync_animation_to_doc(doc)
        if self._pending_folder_sync is not None:
            self._folder_sync_timer.start()
        self.status_message.emit(
            f"Loaded {doc.source_path.name if doc.source_path else ''} · "
            f"{doc.format_name} · {doc.resolution_text}"
        )
        self.document_loaded.emit(doc)

    def _on_deferred_folder_sync(self) -> None:
        if self._pending_folder_sync is None:
            return
        pending = self._pending_folder_sync
        self._pending_folder_sync = None
        if not pending.parent.is_dir():
            return
        if self._viewer_only_mode:
            self._current_folder = pending.parent
            self._current_folder_files = self._viewer_service.list_folder_images(pending.parent)
            self._pending_folder_sync = pending
            if self._current_doc is not None:
                self._update_titles(self._current_doc)
        else:
            self.open_folder(pending.parent, select_file=pending)

    def _on_image_load_error(self, path: Path, err: str) -> None:
        msg = err.splitlines()[0] if err else "Unknown decode error"
        logger.warning("Failed to load %s: %s", path, msg)
        self.status_message.emit(f"Failed to open {path.name}: {msg}")
        ModernModal.warning(self._host, "Cannot Open Image", f"Failed to decode {path.name}.", details=[("Error", msg)])

    def _on_folder_filter_changed(self, text: str) -> None:
        if self._current_folder is None:
            return
        current = self._current_doc.source_path if self._current_doc else None
        files = self._viewer_service.list_folder_images(self._current_folder, search_query=text)
        self._current_folder_files = files
        self._strip.set_folder_files(
            files,
            current=current,
            folder_name=self._current_folder.name,
            total_count=self._total_folder_files_count,
        )
        self._canvas.set_navigation_available(len(files) > 1)
        self.folder_files_changed.emit()

    def _on_zoom_changed(self, percent: float) -> None:
        label = f"{percent:.0f}%"
        self._page.zoom_label.setText(label)
        self._page.qb_zoom_label.setText(label)

    def _update_titles(self, doc: ImageDocument) -> None:
        name = doc.source_path.name if doc.source_path else "Untitled"
        size_str = format_bytes(doc.file_size_bytes)
        idx_str = ""
        if doc.source_path and doc.source_path in self._current_folder_files:
            pos = self._current_folder_files.index(doc.source_path) + 1
            idx_str = f"  ·  {pos} / {len(self._current_folder_files)}"
        meta_text = f"{doc.resolution_text}  ·  {doc.format_name}  ·  {size_str}{idx_str}"
        self._page.quick_info_label.setText(name)
        self._page.quick_meta_label.setText(meta_text)
        self._page.studio_info_label.setText(f"{name}  ·  {meta_text}")
        self._canvas.set_navigation_available(len(self._current_folder_files) > 1)
        self.window_title_changed.emit(f"{name} — {APP_NAME}")

    # --- Animation Playback ---

    def _sync_animation_to_doc(self, doc: ImageDocument) -> None:
        self._anim_timer.stop()
        self._anim_frame_idx = 0
        self._anim_loop_done = 0
        if doc.is_animated:
            self._page.anim_bar.setVisible(True)
            self._page.frame_slider.blockSignals(True)
            self._page.frame_slider.setRange(0, doc.frame_count - 1)
            self._page.frame_slider.setValue(0)
            self._page.frame_slider.blockSignals(False)
            self._page.frame_label.setText(f"Frame 1 / {doc.frame_count}")
            self._anim_playing = True
            self._page.set_playing(True)
            self._anim_timer.start(max(10, doc.frames[0].duration_ms))
        else:
            self._anim_playing = False
            self._page.anim_bar.setVisible(False)

    def _show_animation_frame(self, idx: int) -> None:
        doc = self._current_doc
        if doc is None or not doc.frames:
            return
        idx = max(0, min(doc.frame_count - 1, idx))
        self._anim_frame_idx = idx
        self._canvas.set_pixels(doc.frames[idx].pixels, reset_view=False)
        self._page.frame_slider.blockSignals(True)
        self._page.frame_slider.setValue(idx)
        self._page.frame_slider.blockSignals(False)
        self._page.frame_label.setText(f"Frame {idx + 1} / {doc.frame_count}")

    def _advance_animation_frame(self) -> None:
        doc = self._current_doc
        if not self._anim_playing or doc is None or not doc.is_animated:
            return
        next_idx = self._anim_frame_idx + 1
        if next_idx >= doc.frame_count:
            self._anim_loop_done += 1
            if doc.loop_count > 0 and self._anim_loop_done >= doc.loop_count:
                self._anim_playing = False
                self._page.set_playing(False)
                return
            next_idx = 0
        self._show_animation_frame(next_idx)
        self._anim_timer.start(max(10, doc.frames[next_idx].duration_ms))

    def toggle_animation_playback(self) -> None:
        doc = self._current_doc
        if doc is None or not doc.is_animated:
            return
        self._anim_playing = not self._anim_playing
        if self._anim_playing:
            self._page.set_playing(True)
            self._anim_timer.start(max(10, doc.frames[self._anim_frame_idx].duration_ms))
        else:
            self._anim_timer.stop()
            self._page.set_playing(False)

    def extract_animation_frames(self) -> None:
        doc = self._current_doc
        if doc is None:
            return
        default_dir = doc.source_path.parent if doc.source_path else Path.home()
        folder_str = QFileDialog.getExistingDirectory(
            self._host, "Select Output Folder for Extracted Frames", str(default_dir)
        )
        if not folder_str:
            return
        prefix = doc.source_path.stem if doc.source_path else "frame"
        target_dir = Path(folder_str)
        self._task_manager.submit(
            AnimationEngine.extract_frames,
            doc,
            target_dir,
            prefix=prefix,
            ffmpeg_codec=self._codec_env.ffmpeg_codec,
            on_finished=lambda paths: self._on_frames_extracted(target_dir, len(paths)),
            on_error=lambda err: ModernModal.warning(
                self._host, "Extraction Failed", err.splitlines()[0] if err else "Failed to extract frames."
            ),
        )

    def _on_frames_extracted(self, target_dir: Path, count: int) -> None:
        msg = f"Extracted {count} frames to {target_dir}"
        self.status_message.emit(msg)
        self._toast.success(
            "Frames Extracted",
            f"Saved {count} PNG frames.",
            actions=[ToastAction("Open Folder", lambda: open_folder_in_explorer(target_dir), primary=True)],
        )
