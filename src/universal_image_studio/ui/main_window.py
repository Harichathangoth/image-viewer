"""Main application shell composing pages, shared widgets, and section controllers."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QDragEnterEvent, QDropEvent, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QMainWindow,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from universal_image_studio.codecs import bootstrap_registry
from universal_image_studio.core.document import ImageDocument
from universal_image_studio.core.paths import get_app_asset_path
from universal_image_studio.services import (
    BatchService,
    CodecService,
    CompressionService,
    ConversionService,
    ViewerService,
)
from universal_image_studio.storage import DatabaseManager, SettingsRepository
from universal_image_studio.ui.components import ToastManager
from universal_image_studio.ui.controllers import (
    BatchController,
    ConvertController,
    SettingsController,
    ViewerController,
)
from universal_image_studio.ui.pages import (
    BatchPage,
    ConvertCompressPage,
    SettingsPage,
    ViewerPage,
)
from universal_image_studio.ui.theme import apply_theme
from universal_image_studio.ui.utils import replace_layout_widget
from universal_image_studio.ui.widgets import (
    ImageCanvas,
    Sidebar,
    ThumbnailStrip,
    TopToolbar,
)
from universal_image_studio.version import APP_NAME, APP_VERSION
from universal_image_studio.workers import TaskManager


class MainWindow(QMainWindow):
    """Streamlined main shell delegating workspace behavior to modular section controllers."""

    def __init__(
        self,
        theme_name: str = "dark",
        viewer_service: ViewerService | None = None,
        task_manager: TaskManager | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(f"{APP_NAME} v{APP_VERSION}")
        icon_file = get_app_asset_path("app_icon.ico") or get_app_asset_path("app_icon.png")
        if icon_file is not None:
            self.setWindowIcon(QIcon(str(icon_file)))
        self.resize(1320, 820)
        self.setMinimumSize(960, 640)
        self.setAcceptDrops(True)

        # Core services & repositories
        self.codec_env = bootstrap_registry()
        self.registry = self.codec_env.registry
        self.codec_service = CodecService(self.registry)
        self.conversion_service = ConversionService(self.registry, self.codec_service)
        self.batch_service = BatchService(self.conversion_service)
        self.compression_service = CompressionService(self.codec_service, self.conversion_service)
        self.settings_repo = SettingsRepository(DatabaseManager())
        self.task_manager = task_manager or TaskManager(parent=self)
        self.viewer_service = viewer_service or ViewerService(
            decode_fn=self.codec_service.decode_file,
            supported_extensions_fn=self.registry.supported_decode_extensions,
        )

        # Shell layout
        root = QWidget(self)
        root.setObjectName("MainShell")
        self.setCentralWidget(root)

        outer_layout = QHBoxLayout(root)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.setSpacing(0)

        self.sidebar = Sidebar(root)
        outer_layout.addWidget(self.sidebar)

        workspace_col = QWidget(root)
        workspace_layout = QVBoxLayout(workspace_col)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(0)

        self.toolbar = TopToolbar(workspace_col)
        workspace_layout.addWidget(self.toolbar)

        self.stack = QStackedWidget(workspace_col)
        self.viewer_page = ViewerPage(self.stack)
        self.viewer_canvas = ImageCanvas(self.viewer_page, show_overlay_nav=True)
        self.viewer_page.set_canvas_widget(self.viewer_canvas)

        self.convert_page = ConvertCompressPage(self.stack)
        self.convert_canvas = ImageCanvas(self.convert_page)
        replace_layout_widget(self.convert_page.preview_host_layout, self.convert_canvas)

        self.batch_page = BatchPage(self.stack)
        self.settings_page = SettingsPage(self.stack)

        self.pages: dict[str, QWidget] = {
            "viewer": self.viewer_page,
            "convert": self.convert_page,
            "batch": self.batch_page,
            "settings": self.settings_page,
        }
        for page in self.pages.values():
            self.stack.addWidget(page)

        workspace_layout.addWidget(self.stack, 1)

        self.thumbnail_strip = ThumbnailStrip(workspace_col)
        self.thumbnail_strip.setVisible(False)
        workspace_layout.addWidget(self.thumbnail_strip)

        outer_layout.addWidget(workspace_col, 1)

        self.toast = ToastManager(self)

        self._populate_encode_format_combos()

        # Section controllers
        self.settings_ctrl = SettingsController(
            host=self,
            settings_page=self.settings_page,
            convert_page=self.convert_page,
            batch_page=self.batch_page,
            settings_repo=self.settings_repo,
            registry=self.registry,
            toast=self.toast,
            parent=self,
        )
        self.viewer_ctrl = ViewerController(
            host=self,
            page=self.viewer_page,
            canvas=self.viewer_canvas,
            thumbnail_strip=self.thumbnail_strip,
            viewer_service=self.viewer_service,
            task_manager=self.task_manager,
            codec_env=self.codec_env,
            toast=self.toast,
            parent=self,
        )
        self.convert_ctrl = ConvertController(
            host=self,
            page=self.convert_page,
            canvas=self.convert_canvas,
            registry=self.registry,
            conversion_service=self.conversion_service,
            compression_service=self.compression_service,
            task_manager=self.task_manager,
            toast=self.toast,
            get_settings=lambda: self.settings_ctrl.current_settings,
            parent=self,
        )
        self.batch_ctrl = BatchController(
            host=self,
            page=self.batch_page,
            batch_service=self.batch_service,
            viewer_service=self.viewer_service,
            task_manager=self.task_manager,
            toast=self.toast,
            get_current_folder=lambda: self.viewer_ctrl.current_folder,
            parent=self,
        )

        self._theme_name = theme_name
        saved_theme = self.settings_ctrl.current_settings.theme
        if theme_name == "dark" and saved_theme in ("dark", "light"):
            self._theme_name = saved_theme

        self._wire_shell_signals()
        self._install_shortcuts()
        self.set_theme(self._theme_name)
        self.navigate_to("viewer")

    def _populate_encode_format_combos(self) -> None:
        encode_formats = self.registry.supported_encode_formats()
        for combo in (self.convert_page.format_combo, self.batch_page.format_combo):
            combo.blockSignals(True)
            combo.clear()
            for spec in encode_formats:
                combo.addItem(f"{spec.display_name} ({spec.extensions[0]})", spec.format_id)
            combo.blockSignals(False)

    def _wire_shell_signals(self) -> None:
        self.sidebar.page_selected.connect(self.navigate_to)

        self.toolbar.open_file_clicked.connect(self.viewer_ctrl.prompt_open_file)
        self.toolbar.open_folder_clicked.connect(self.viewer_ctrl.prompt_open_folder)
        self.toolbar.quick_view_clicked.connect(lambda: self.set_viewer_only_mode(True))
        self.toolbar.theme_toggle_clicked.connect(self.toggle_theme)

        self.viewer_canvas.fullscreen_requested.connect(self.toggle_fullscreen)
        self.viewer_page.fullscreen_clicked.connect(self.toggle_fullscreen)

        self.viewer_ctrl.document_loaded.connect(self.convert_ctrl.sync_document)
        self.viewer_ctrl.folder_files_changed.connect(self._update_thumbnail_strip_visibility)
        self.viewer_ctrl.viewer_only_changed.connect(self._on_viewer_only_changed)
        self.viewer_ctrl.navigate_requested.connect(self.navigate_to)
        self.viewer_ctrl.convert_requested.connect(self._open_convert_for_current)
        self.viewer_ctrl.window_title_changed.connect(self.setWindowTitle)

        self.convert_ctrl.view_image_requested.connect(self.open_image_path)
        self.batch_ctrl.view_image_requested.connect(self.open_image_path)
        self.settings_ctrl.theme_requested.connect(self.set_theme)

    def _install_shortcuts(self) -> None:
        bindings = (
            ("Ctrl+O", self.viewer_ctrl.prompt_open_file),
            ("Ctrl+Shift+O", self.viewer_ctrl.prompt_open_folder),
            ("Ctrl+=", self.viewer_canvas.zoom_in),
            ("Ctrl+-", self.viewer_canvas.zoom_out),
            ("Ctrl+0", self.viewer_canvas.fit_to_screen),
            ("Ctrl+1", self.viewer_canvas.actual_size),
            ("Ctrl+C", self._copy_viewer_image),
            ("F11", self.toggle_fullscreen),
            ("Escape", self._exit_fullscreen_if_active),
            ("Left", self.viewer_ctrl.navigate_prev),
            ("Right", self.viewer_ctrl.navigate_next),
            ("Space", self.viewer_ctrl.toggle_animation_playback),
        )
        for key_seq, handler in bindings:
            shortcut = QShortcut(QKeySequence(key_seq), self)
            shortcut.activated.connect(handler)

    def closeEvent(self, event) -> None:
        self.viewer_ctrl.shutdown()
        self.convert_ctrl.shutdown()
        self.batch_ctrl.shutdown()
        self.task_manager.wait_for_done(2000)
        super().closeEvent(event)

    @property
    def current_page_key(self) -> str:
        return self.sidebar.active_key

    @property
    def current_document(self) -> ImageDocument | None:
        return self.viewer_ctrl.current_document

    @property
    def theme_name(self) -> str:
        return self._theme_name

    @property
    def is_viewer_only_mode(self) -> bool:
        return self.viewer_ctrl.is_viewer_only_mode

    def set_viewer_only_mode(self, enabled: bool) -> None:
        self.viewer_ctrl.set_viewer_only_mode(enabled)

    def open_folder(self, folder: Path, select_file: Path | None = None) -> None:
        self.viewer_ctrl.open_folder(folder, select_file=select_file)

    def open_image_path(
        self,
        path: Path,
        *,
        refresh_folder: bool = True,
        defer_folder_scan: bool = False,
    ) -> None:
        self.viewer_ctrl.open_image_path(
            path, refresh_folder=refresh_folder, defer_folder_scan=defer_folder_scan
        )

    def handle_external_open_request(self, raw_path: str, viewer_only: bool = True) -> None:
        self.viewer_ctrl.handle_external_open_request(raw_path, viewer_only=viewer_only)
        self.show()
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()

    def navigate_to(self, page_key: str) -> None:
        if page_key not in self.pages:
            return
        if self.sidebar.active_key != page_key:
            self.sidebar.blockSignals(True)
            self.sidebar.select_page(page_key)
            self.sidebar.blockSignals(False)
        self.stack.setCurrentWidget(self.pages[page_key])
        self._update_thumbnail_strip_visibility()
        if page_key == "convert":
            self.convert_ctrl.refresh_warnings()

    def _on_viewer_only_changed(self, enabled: bool) -> None:
        self.sidebar.setVisible(not enabled)
        self.toolbar.setVisible(not enabled)
        self._update_thumbnail_strip_visibility()

    def _update_thumbnail_strip_visibility(self) -> None:
        has_multiple = (
            self.viewer_ctrl.total_folder_files_count > 1
            or len(self.viewer_ctrl.current_folder_files) > 1
        )
        show = (
            not self.viewer_ctrl.is_viewer_only_mode
            and self.current_page_key == "viewer"
            and has_multiple
        )
        self.thumbnail_strip.setVisible(show)

    def _open_convert_for_current(self) -> None:
        self.navigate_to("convert")
        if self.viewer_ctrl.current_document is not None:
            self.convert_ctrl.run_estimate()

    def set_theme(self, theme_name: str) -> None:
        self._theme_name = "light" if theme_name.lower() == "light" else "dark"
        palette = apply_theme(QApplication.instance(), self._theme_name)
        self.sidebar.refresh_icons(palette.text_secondary, palette.text_main)
        self.toolbar.refresh_icons(palette.text_secondary, palette.text_main)
        self.viewer_page.refresh_icons(palette.text_secondary, palette.text_main)
        self.settings_page.refresh_icons(palette.text_muted, palette.text_main)
        self.viewer_canvas.apply_theme(palette)
        self.convert_canvas.apply_theme(palette)
        self.thumbnail_strip.apply_theme(palette)

    def toggle_theme(self) -> None:
        self.set_theme("light" if self._theme_name == "dark" else "dark")

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.showNormal()
        else:
            self.showFullScreen()

    def _exit_fullscreen_if_active(self) -> None:
        if self.isFullScreen():
            self.showNormal()

    def _copy_viewer_image(self) -> None:
        if self.current_page_key == "viewer":
            self.viewer_ctrl.copy_to_clipboard()

    # --- Drag and Drop ---

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    event.acceptProposedAction()
                    return
        super().dragEnterEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        if event.mimeData().hasUrls():
            for url in event.mimeData().urls():
                if url.isLocalFile():
                    local = Path(url.toLocalFile())
                    if local.is_dir():
                        self.open_folder(local)
                    elif local.is_file():
                        self.open_image_path(local)
                    event.acceptProposedAction()
                    return
        super().dropEvent(event)
