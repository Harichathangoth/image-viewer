"""Image viewer page with clean Studio mode and distraction-free Quick Viewer mode."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from universal_image_studio.ui.icons import make_icon

from .base_page import BasePage


class ViewerPage(BasePage):
    """Interactive image preview workspace with folder navigation, info button, and Quick Viewer bar."""

    page_key = "viewer"

    open_file_clicked = Signal()
    prev_image_clicked = Signal()
    next_image_clicked = Signal()
    play_pause_clicked = Signal()
    extract_frames_clicked = Signal()
    zoom_in_clicked = Signal()
    zoom_out_clicked = Signal()
    zoom_fit_clicked = Signal()
    zoom_actual_clicked = Signal()
    rotate_quick_clicked = Signal()
    fullscreen_clicked = Signal()
    info_clicked = Signal()
    convert_image_clicked = Signal()
    open_in_studio_clicked = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(
            "Viewer",
            "Drop an image or folder anywhere to view.",
            parent,
        )

        # Studio Viewer compact header actions
        self.studio_info_label = QLabel("No image loaded", self)
        self.studio_info_label.setObjectName("MutedLabel")

        self.zoom_out_btn = QPushButton(self)
        self.zoom_out_btn.setObjectName("ToolButton")
        self.zoom_out_btn.setToolTip("Zoom Out (Ctrl+-)")
        self.zoom_out_btn.setIcon(make_icon("zoom_out", "#E2E8F0", 16))
        self.zoom_out_btn.clicked.connect(self.zoom_out_clicked)

        self.zoom_label = QLabel("100%", self)
        self.zoom_label.setObjectName("MutedLabel")
        self.zoom_label.setMinimumWidth(42)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.zoom_in_btn = QPushButton(self)
        self.zoom_in_btn.setObjectName("ToolButton")
        self.zoom_in_btn.setToolTip("Zoom In (Ctrl+=)")
        self.zoom_in_btn.setIcon(make_icon("zoom_in", "#E2E8F0", 16))
        self.zoom_in_btn.clicked.connect(self.zoom_in_clicked)

        self.fit_btn = QPushButton("Fit", self)
        self.fit_btn.setObjectName("ToolButton")
        self.fit_btn.clicked.connect(self.zoom_fit_clicked)

        self.actual_btn = QPushButton("1:1", self)
        self.actual_btn.setObjectName("ToolButton")
        self.actual_btn.clicked.connect(self.zoom_actual_clicked)

        self.rotate_btn = QPushButton(self)
        self.rotate_btn.setObjectName("ToolButton")
        self.rotate_btn.setToolTip("Rotate 90°")
        self.rotate_btn.setIcon(make_icon("rotate", "#E2E8F0", 16))
        self.rotate_btn.clicked.connect(self.rotate_quick_clicked)

        self.info_btn = QPushButton("Info", self)
        self.info_btn.setObjectName("ToolButton")
        self.info_btn.setToolTip("Show Image Details")
        self.info_btn.clicked.connect(self.info_clicked)

        self.convert_shortcut_btn = QPushButton("Convert / Compress", self)
        self.convert_shortcut_btn.setObjectName("PrimaryButton")
        self.convert_shortcut_btn.clicked.connect(self.convert_image_clicked)

        self.fullscreen_btn = QPushButton(self)
        self.fullscreen_btn.setObjectName("ToolButton")
        self.fullscreen_btn.setToolTip("Fullscreen (F11)")
        self.fullscreen_btn.setIcon(make_icon("fullscreen", "#E2E8F0", 16))
        self.fullscreen_btn.clicked.connect(self.fullscreen_clicked)

        for w in (
            self.studio_info_label,
            self.zoom_out_btn,
            self.zoom_label,
            self.zoom_in_btn,
            self.fit_btn,
            self.actual_btn,
            self.rotate_btn,
            self.info_btn,
            self.fullscreen_btn,
            self.convert_shortcut_btn,
        ):
            self.header_actions.addWidget(w)

        # Sleek Photos-style top bar shown in Quick Viewer mode
        self.quick_bar = QWidget(self)
        self.quick_bar.setObjectName("QuickViewerBar")
        self.quick_bar.setFixedHeight(46)
        qb_layout = QHBoxLayout(self.quick_bar)
        qb_layout.setContentsMargins(12, 4, 12, 4)
        qb_layout.setSpacing(4)

        self.qb_open_btn = QPushButton(self.quick_bar)
        self.qb_open_btn.setObjectName("ToolButton")
        self.qb_open_btn.setToolTip("Open Image (Ctrl+O)")
        self.qb_open_btn.setIcon(make_icon("open", "#E2E8F0", 16))
        self.qb_open_btn.clicked.connect(self.open_file_clicked)

        self.qb_prev_btn = QPushButton(self.quick_bar)
        self.qb_prev_btn.setObjectName("ToolButton")
        self.qb_prev_btn.setToolTip("Previous Image (Left)")
        self.qb_prev_btn.setIcon(make_icon("prev", "#E2E8F0", 16))
        self.qb_prev_btn.clicked.connect(self.prev_image_clicked)

        self.qb_next_btn = QPushButton(self.quick_bar)
        self.qb_next_btn.setObjectName("ToolButton")
        self.qb_next_btn.setToolTip("Next Image (Right)")
        self.qb_next_btn.setIcon(make_icon("next", "#E2E8F0", 16))
        self.qb_next_btn.clicked.connect(self.next_image_clicked)

        self.quick_info_label = QLabel("No image loaded", self.quick_bar)
        self.quick_info_label.setObjectName("SectionTitle")
        self.quick_meta_label = QLabel("", self.quick_bar)
        self.quick_meta_label.setObjectName("MutedLabel")

        self.qb_zoom_out_btn = QPushButton(self.quick_bar)
        self.qb_zoom_out_btn.setObjectName("ToolButton")
        self.qb_zoom_out_btn.setToolTip("Zoom Out (Ctrl+-)")
        self.qb_zoom_out_btn.setIcon(make_icon("zoom_out", "#E2E8F0", 16))
        self.qb_zoom_out_btn.clicked.connect(self.zoom_out_clicked)

        self.qb_zoom_label = QLabel("100%", self.quick_bar)
        self.qb_zoom_label.setObjectName("MutedLabel")
        self.qb_zoom_label.setMinimumWidth(42)
        self.qb_zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.qb_zoom_in_btn = QPushButton(self.quick_bar)
        self.qb_zoom_in_btn.setObjectName("ToolButton")
        self.qb_zoom_in_btn.setToolTip("Zoom In (Ctrl+=)")
        self.qb_zoom_in_btn.setIcon(make_icon("zoom_in", "#E2E8F0", 16))
        self.qb_zoom_in_btn.clicked.connect(self.zoom_in_clicked)

        self.qb_fit_btn = QPushButton("Fit", self.quick_bar)
        self.qb_fit_btn.setObjectName("ToolButton")
        self.qb_fit_btn.setIcon(make_icon("fit", "#E2E8F0", 15))
        self.qb_fit_btn.clicked.connect(self.zoom_fit_clicked)

        self.qb_actual_btn = QPushButton("1:1", self.quick_bar)
        self.qb_actual_btn.setObjectName("ToolButton")
        self.qb_actual_btn.clicked.connect(self.zoom_actual_clicked)

        self.qb_rotate_btn = QPushButton(self.quick_bar)
        self.qb_rotate_btn.setObjectName("ToolButton")
        self.qb_rotate_btn.setToolTip("Rotate 90°")
        self.qb_rotate_btn.setIcon(make_icon("rotate", "#E2E8F0", 16))
        self.qb_rotate_btn.clicked.connect(self.rotate_quick_clicked)

        self.qb_fullscreen_btn = QPushButton(self.quick_bar)
        self.qb_fullscreen_btn.setObjectName("ToolButton")
        self.qb_fullscreen_btn.setToolTip("Fullscreen (F11)")
        self.qb_fullscreen_btn.setIcon(make_icon("fullscreen", "#E2E8F0", 16))
        self.qb_fullscreen_btn.clicked.connect(self.fullscreen_clicked)

        self.open_studio_btn = QPushButton("Open in Studio", self.quick_bar)
        self.open_studio_btn.setObjectName("PrimaryButton")
        self.open_studio_btn.setIcon(make_icon("studio", "#FFFFFF", 15))
        self.open_studio_btn.clicked.connect(self.open_in_studio_clicked)

        qb_layout.addWidget(self.qb_open_btn)
        qb_layout.addWidget(self.qb_prev_btn)
        qb_layout.addWidget(self.qb_next_btn)
        qb_layout.addSpacing(8)
        qb_layout.addWidget(self.quick_info_label)
        qb_layout.addSpacing(8)
        qb_layout.addWidget(self.quick_meta_label, 1)
        qb_layout.addWidget(self.qb_zoom_out_btn)
        qb_layout.addWidget(self.qb_zoom_label)
        qb_layout.addWidget(self.qb_zoom_in_btn)
        qb_layout.addWidget(self.qb_fit_btn)
        qb_layout.addWidget(self.qb_actual_btn)
        qb_layout.addWidget(self.qb_rotate_btn)
        qb_layout.addWidget(self.qb_fullscreen_btn)
        qb_layout.addSpacing(8)
        qb_layout.addWidget(self.open_studio_btn)

        self.quick_bar.setVisible(False)
        self.root_layout.insertWidget(0, self.quick_bar)

        self.canvas_host = QFrame(self)
        self.canvas_host.setObjectName("ViewerCanvasHost")
        self.canvas_host.setProperty("compact", False)
        self.canvas_host_layout = QVBoxLayout(self.canvas_host)
        self.canvas_host_layout.setContentsMargins(4, 4, 4, 4)
        self.root_layout.addWidget(self.canvas_host, 1)

        self._play_icon_color = "#E2E8F0"
        self._anim_playing_ui = False

        # Animation bar (shown when active document has >1 frame)
        self.anim_bar = self.make_card()
        anim_layout = QHBoxLayout(self.anim_bar)
        anim_layout.setContentsMargins(12, 8, 12, 8)
        self.play_btn = QPushButton("Play", self.anim_bar)
        self.play_btn.setIcon(make_icon("play", self._play_icon_color, 14))
        self.play_btn.clicked.connect(self.play_pause_clicked)
        self.frame_slider = QSlider(Qt.Orientation.Horizontal, self.anim_bar)
        self.frame_slider.setMinimum(0)
        self.frame_slider.setMaximum(0)
        self.frame_label = QLabel("Frame 1 / 1", self.anim_bar)
        self.extract_btn = QPushButton("Extract Frames", self.anim_bar)
        self.extract_btn.clicked.connect(self.extract_frames_clicked)
        anim_layout.addWidget(self.play_btn)
        anim_layout.addWidget(self.frame_slider, 1)
        anim_layout.addWidget(self.frame_label)
        anim_layout.addWidget(self.extract_btn)
        self.anim_bar.setVisible(False)
        self.root_layout.addWidget(self.anim_bar)

    def set_playing(self, playing: bool) -> None:
        self._anim_playing_ui = playing
        self.play_btn.setText("Pause" if playing else "Play")
        self.play_btn.setIcon(
            make_icon("pause" if playing else "play", self._play_icon_color, 14)
        )

    def refresh_icons(self, color: str, button_color: str | None = None) -> None:
        self._play_icon_color = button_color or color
        self.play_btn.setIcon(
            make_icon("pause" if self._anim_playing_ui else "play", self._play_icon_color, 14)
        )
        for btn, icon_name in (
            (self.zoom_out_btn, "zoom_out"),
            (self.zoom_in_btn, "zoom_in"),
            (self.fit_btn, "fit"),
            (self.rotate_btn, "rotate"),
            (self.fullscreen_btn, "fullscreen"),
            (self.qb_open_btn, "open"),
            (self.qb_prev_btn, "prev"),
            (self.qb_next_btn, "next"),
            (self.qb_zoom_out_btn, "zoom_out"),
            (self.qb_zoom_in_btn, "zoom_in"),
            (self.qb_fit_btn, "fit"),
            (self.qb_rotate_btn, "rotate"),
            (self.qb_fullscreen_btn, "fullscreen"),
        ):
            btn.setIcon(make_icon(icon_name, color, 16))

    def set_compact_mode(self, enabled: bool) -> None:
        """Toggle Photos-style distraction-free layout vs full Studio Viewer page."""
        self.quick_bar.setVisible(enabled)
        self.title_label.setVisible(not enabled)
        self.subtitle_label.setVisible(not enabled)
        for w in (
            self.studio_info_label,
            self.zoom_out_btn,
            self.zoom_label,
            self.zoom_in_btn,
            self.fit_btn,
            self.actual_btn,
            self.rotate_btn,
            self.info_btn,
            self.fullscreen_btn,
            self.convert_shortcut_btn,
        ):
            w.setVisible(not enabled)

        self.canvas_host.setProperty("compact", enabled)
        self.canvas_host.style().unpolish(self.canvas_host)
        self.canvas_host.style().polish(self.canvas_host)
        if enabled:
            self.root_layout.setContentsMargins(0, 0, 0, 0)
            self.root_layout.setSpacing(0)
            self.canvas_host_layout.setContentsMargins(0, 0, 0, 0)
        else:
            self.root_layout.setContentsMargins(16, 14, 16, 14)
            self.root_layout.setSpacing(10)
            self.canvas_host_layout.setContentsMargins(4, 4, 4, 4)

    def set_canvas_widget(self, widget: QWidget) -> None:
        while self.canvas_host_layout.count():
            item = self.canvas_host_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(None)
        self.canvas_host_layout.addWidget(widget)
