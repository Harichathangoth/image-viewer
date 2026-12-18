"""Theme palettes, QPalette setup, typography, and QSS stylesheets for Universal Image Studio."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QCoreApplication
from PySide6.QtGui import QColor, QFont, QFontDatabase, QPalette
from PySide6.QtWidgets import QApplication

from universal_image_studio.core.paths import get_cache_dir

_CHECK_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" '
    'fill="none" stroke="#FFFFFF" stroke-width="3" stroke-linecap="round" '
    'stroke-linejoin="round"><polyline points="5 12.5 10 17.5 19 6.5"/></svg>'
)


def _get_check_icon_url() -> str:
    """Return a forward-slash file path for the white checkmark SVG used by QCheckBox."""
    bundled = Path(__file__).resolve().parent / "assets" / "check_white.svg"
    if bundled.is_file():
        return bundled.as_posix()
    cached = get_cache_dir() / "check_white.svg"
    if not cached.is_file():
        cached.write_text(_CHECK_SVG, encoding="utf-8")
    return cached.as_posix()


@dataclass(frozen=True, slots=True)
class ThemePalette:
    name: str
    bg_main: str
    bg_sidebar: str
    bg_panel: str
    bg_elevated: str
    bg_input: str
    border_subtle: str
    border_strong: str
    primary: str
    primary_hover: str
    secondary: str
    text_main: str
    text_secondary: str
    text_muted: str
    success: str
    warning: str
    danger: str


DARK_PALETTE = ThemePalette(
    name="dark",
    bg_main="#0B0F19",
    bg_sidebar="#111827",
    bg_panel="#171F2E",
    bg_elevated="#1E293B",
    bg_input="#0F172A",
    border_subtle="#243044",
    border_strong="#334155",
    primary="#3B82F6",
    primary_hover="#2563EB",
    secondary="#8B5CF6",
    text_main="#F8FAFC",
    text_secondary="#94A3B8",
    text_muted="#64748B",
    success="#10B981",
    warning="#F59E0B",
    danger="#EF4444",
)

LIGHT_PALETTE = ThemePalette(
    name="light",
    bg_main="#F1F5F9",
    bg_sidebar="#FFFFFF",
    bg_panel="#FFFFFF",
    bg_elevated="#E2E8F0",
    bg_input="#F8FAFC",
    border_subtle="#CBD5E1",
    border_strong="#94A3B8",
    primary="#2563EB",
    primary_hover="#1D4ED8",
    secondary="#7C3AED",
    text_main="#0F172A",
    text_secondary="#475569",
    text_muted="#64748B",
    success="#059669",
    warning="#D97706",
    danger="#DC2626",
)


def get_palette(theme_name: str = "dark") -> ThemePalette:
    return LIGHT_PALETTE if theme_name.lower() == "light" else DARK_PALETTE


def get_active_palette() -> ThemePalette:
    app = QApplication.instance()
    if app is not None:
        active = app.property("uis_theme")
        if isinstance(active, str):
            return get_palette(active)
    return DARK_PALETTE


def build_qt_palette(palette: ThemePalette) -> QPalette:
    """Build a QPalette so Fusion native indicators (checkboxes, spin arrows, menus) match."""
    qp = QPalette()
    qp.setColor(QPalette.ColorRole.Window, QColor(palette.bg_main))
    qp.setColor(QPalette.ColorRole.WindowText, QColor(palette.text_main))
    qp.setColor(QPalette.ColorRole.Base, QColor(palette.bg_input))
    qp.setColor(QPalette.ColorRole.AlternateBase, QColor(palette.bg_panel))
    qp.setColor(QPalette.ColorRole.ToolTipBase, QColor(palette.bg_panel))
    qp.setColor(QPalette.ColorRole.ToolTipText, QColor(palette.text_main))
    qp.setColor(QPalette.ColorRole.Text, QColor(palette.text_main))
    qp.setColor(QPalette.ColorRole.Button, QColor(palette.bg_elevated))
    qp.setColor(QPalette.ColorRole.ButtonText, QColor(palette.text_main))
    qp.setColor(QPalette.ColorRole.Highlight, QColor(palette.primary))
    qp.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    qp.setColor(QPalette.ColorRole.PlaceholderText, QColor(palette.text_muted))
    qp.setColor(QPalette.ColorRole.Mid, QColor(palette.border_subtle))
    qp.setColor(QPalette.ColorRole.Dark, QColor(palette.border_strong))
    qp.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.Text, QColor(palette.text_muted))
    qp.setColor(QPalette.ColorGroup.Disabled, QPalette.ColorRole.ButtonText, QColor(palette.text_muted))
    return qp


def build_stylesheet(palette: ThemePalette) -> str:
    """Generate the application QSS stylesheet from the given palette."""
    p = palette
    is_light = p.name == "light"
    nav_btn_bg = "rgba(255, 255, 255, 0.88)" if is_light else "rgba(17, 24, 39, 0.78)"
    nav_btn_disabled_bg = "rgba(255, 255, 255, 0.35)" if is_light else "rgba(17, 24, 39, 0.25)"
    nav_active_bg = "rgba(37, 99, 235, 0.12)" if is_light else "rgba(59, 130, 246, 0.16)"
    nav_active_border = "rgba(37, 99, 235, 0.45)" if is_light else "rgba(59, 130, 246, 0.45)"
    diff_new_bg = "rgba(37, 99, 235, 0.10)" if is_light else "rgba(59, 130, 246, 0.14)"
    diff_new_border = "rgba(37, 99, 235, 0.35)" if is_light else "rgba(59, 130, 246, 0.40)"
    success_bg = "rgba(5, 150, 105, 0.08)" if is_light else "rgba(16, 185, 129, 0.10)"
    check_border = p.text_muted if is_light else p.border_strong
    check_icon_url = _get_check_icon_url()

    return f"""
QMainWindow, QWidget#MainShell, QDialog {{
    background-color: {p.bg_main};
    color: {p.text_main};
    font-family: "Inter", "Segoe UI", sans-serif;
    font-size: 13px;
}}

QWidget {{
    color: {p.text_main};
    font-family: "Inter", "Segoe UI", sans-serif;
}}

QToolTip {{
    background-color: {p.bg_panel};
    color: {p.text_main};
    border: 1px solid {p.border_strong};
    border-radius: 6px;
    padding: 5px 8px;
}}

QWidget#Sidebar {{
    background-color: {p.bg_sidebar};
    border-right: 1px solid {p.border_subtle};
}}

QFrame#SidebarDivider {{
    background-color: {p.border_subtle};
    border: none;
    max-height: 1px;
    min-height: 1px;
    margin: 6px 0px;
}}

QWidget#TopToolbar {{
    background-color: {p.bg_sidebar};
    border-bottom: 1px solid {p.border_subtle};
}}

QWidget#QuickViewerBar {{
    background-color: {p.bg_sidebar};
    border-bottom: 1px solid {p.border_subtle};
}}

QFrame#ViewerCanvasHost {{
    background-color: {p.bg_main};
    border: 1px solid {p.border_subtle};
    border-radius: 10px;
}}

QFrame#ViewerCanvasHost[compact="true"] {{
    background-color: {p.bg_main};
    border: none;
    border-radius: 0px;
}}

QPushButton#FloatingNavButton {{
    background-color: {nav_btn_bg};
    color: {p.text_main};
    border: 1px solid {p.border_strong};
    border-radius: 20px;
    padding: 0px;
}}

QPushButton#FloatingNavButton:hover {{
    background-color: {p.primary};
    color: #FFFFFF;
    border-color: {p.primary};
}}

QPushButton#FloatingNavButton:disabled {{
    background-color: {nav_btn_disabled_bg};
    border-color: transparent;
}}

QWidget#InspectorPanel, QWidget#ThumbnailStrip {{
    background-color: {p.bg_panel};
    border-left: 1px solid {p.border_subtle};
}}

QWidget#ThumbnailStrip {{
    border-left: none;
    border-top: 1px solid {p.border_subtle};
}}

QListWidget#ThumbnailList {{
    background-color: transparent;
    border: none;
    outline: none;
}}

QListWidget#ThumbnailList::item {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 4px;
    color: {p.text_secondary};
}}

QListWidget#ThumbnailList::item:hover {{
    background-color: {p.bg_elevated};
    border-color: {p.border_subtle};
    color: {p.text_main};
}}

QListWidget#ThumbnailList::item:selected {{
    background-color: {nav_active_bg};
    border: 2px solid {p.primary};
    color: {p.text_main};
}}

QFrame#Card, QWidget#Card {{
    background-color: {p.bg_panel};
    border: 1px solid {p.border_subtle};
    border-radius: 10px;
}}

QFrame#SubCard {{
    background-color: {p.bg_input};
    border: 1px solid {p.border_subtle};
    border-radius: 8px;
}}

QFrame#SuccessBanner {{
    background-color: {success_bg};
    border: 1px solid {p.success};
    border-radius: 8px;
}}

QLabel#SuccessTitle {{
    color: {p.success};
    font-weight: 600;
}}

QLabel#PageTitle {{
    font-size: 20px;
    font-weight: 700;
    color: {p.text_main};
}}

QLabel#SectionTitle {{
    font-size: 14px;
    font-weight: 600;
    color: {p.text_main};
}}

QLabel#MutedLabel {{
    color: {p.text_secondary};
    font-size: 12px;
}}

QLabel#BrandTitle {{
    font-size: 15px;
    font-weight: 700;
    color: {p.text_main};
}}

QLabel#BrandSubtitle {{
    font-size: 11px;
    color: {p.text_secondary};
}}

QPushButton {{
    background-color: {p.bg_elevated};
    color: {p.text_main};
    border: 1px solid {p.border_subtle};
    border-radius: 7px;
    padding: 7px 14px;
    font-weight: 500;
}}

QPushButton:hover {{
    background-color: {p.border_subtle};
    border-color: {p.border_strong};
}}

QPushButton:pressed {{
    background-color: {p.bg_input};
}}

QPushButton:disabled {{
    color: {p.text_muted};
    background-color: {p.bg_input};
    border-color: {p.border_subtle};
}}

QPushButton#PrimaryButton {{
    background-color: {p.primary};
    color: #FFFFFF;
    border: 1px solid {p.primary};
    font-weight: 600;
}}

QPushButton#PrimaryButton:hover {{
    background-color: {p.primary_hover};
    border-color: {p.primary_hover};
}}

QPushButton#PrimaryButton:disabled {{
    color: {p.text_muted};
    background-color: {p.bg_elevated};
    border: 1px solid {p.border_subtle};
}}

QPushButton#AccentButton {{
    background-color: {p.secondary};
    color: #FFFFFF;
    border: 1px solid {p.secondary};
    font-weight: 600;
}}

QPushButton#DangerButton {{
    background-color: {p.danger};
    color: #FFFFFF;
    border: 1px solid {p.danger};
}}

QPushButton#DangerButton:disabled {{
    color: {p.text_muted};
    background-color: {p.bg_elevated};
    border-color: {p.border_subtle};
}}

QPushButton#NavButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 8px;
    text-align: left;
    padding: 9px 12px;
    color: {p.text_secondary};
    font-weight: 500;
}}

QPushButton#NavButton:hover {{
    background-color: {p.bg_elevated};
    color: {p.text_main};
}}

QPushButton#NavButton[active="true"] {{
    background-color: {nav_active_bg};
    border: 1px solid {nav_active_border};
    color: {p.text_main};
    font-weight: 600;
}}

QPushButton#ToolButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 6px;
    padding: 5px 10px;
    color: {p.text_secondary};
}}

QPushButton#ToolButton:hover {{
    background-color: {p.bg_elevated};
    color: {p.text_main};
}}

QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QPlainTextEdit, QTextEdit {{
    background-color: {p.bg_input};
    color: {p.text_main};
    border: 1px solid {p.border_subtle};
    border-radius: 7px;
    padding: 6px 10px;
    selection-background-color: {p.primary};
    selection-color: #FFFFFF;
}}

QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
    border-color: {p.primary};
}}

QComboBox::drop-down {{
    border: none;
    width: 24px;
}}

QComboBox QAbstractItemView {{
    background-color: {p.bg_panel};
    color: {p.text_main};
    border: 1px solid {p.border_strong};
    selection-background-color: {p.primary};
    selection-color: #FFFFFF;
}}

QCheckBox {{
    color: {p.text_main};
    spacing: 8px;
}}

QCheckBox::indicator {{
    width: 16px;
    height: 16px;
    border-radius: 4px;
    border: 2px solid {check_border};
    background-color: {p.bg_input};
}}

QCheckBox::indicator:hover {{
    border-color: {p.primary};
}}

QCheckBox::indicator:checked {{
    background-color: {p.primary};
    border-color: {p.primary};
    image: url("{check_icon_url}");
}}

QCheckBox::indicator:disabled {{
    background-color: {p.bg_elevated};
    border-color: {p.border_subtle};
}}

QMenu {{
    background-color: {p.bg_panel};
    color: {p.text_main};
    border: 1px solid {p.border_strong};
    border-radius: 8px;
    padding: 6px 4px;
}}

QMenu::item {{
    padding: 6px 18px;
    border-radius: 5px;
}}

QMenu::item:selected {{
    background-color: {p.primary};
    color: #FFFFFF;
}}

QMenu::separator {{
    height: 1px;
    background: {p.border_subtle};
    margin: 4px 8px;
}}

QSlider:horizontal {{
    min-height: 24px;
    max-height: 24px;
    background: transparent;
}}

QSlider::groove:horizontal {{
    height: 6px;
    background: {p.bg_input};
    border: 1px solid {p.border_subtle};
    border-radius: 3px;
}}

QSlider::handle:horizontal {{
    background: {p.primary};
    border: 2px solid {p.bg_panel};
    width: 14px;
    height: 14px;
    margin: -6px 0;
    border-radius: 9px;
}}

QSlider::handle:horizontal:hover {{
    background: {p.primary_hover};
    border: 2px solid #FFFFFF;
}}

QSlider::sub-page:horizontal {{
    background: {p.primary};
    height: 6px;
    border: 1px solid {p.primary};
    border-radius: 3px;
}}

QSlider::add-page:horizontal {{
    background: {p.bg_input};
    height: 6px;
    border: 1px solid {p.border_subtle};
    border-radius: 3px;
}}

QProgressBar {{
    background-color: {p.bg_input};
    border: 1px solid {p.border_subtle};
    border-radius: 6px;
    text-align: center;
    color: {p.text_main};
    min-height: 14px;
}}

QProgressBar::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {p.primary}, stop:1 {p.secondary});
    border-radius: 5px;
}}

QTableWidget, QTreeWidget, QListWidget {{
    background-color: {p.bg_panel};
    alternate-background-color: {p.bg_input};
    color: {p.text_main};
    border: 1px solid {p.border_subtle};
    border-radius: 8px;
    gridline-color: {p.border_subtle};
}}

QTableWidget::item:selected, QListWidget::item:selected {{
    background-color: {nav_active_bg};
    color: {p.text_main};
}}

QHeaderView::section {{
    background-color: {p.bg_sidebar};
    color: {p.text_secondary};
    padding: 6px 10px;
    border: none;
    border-bottom: 1px solid {p.border_subtle};
    font-weight: 600;
}}

QScrollArea {{
    border: none;
    background: transparent;
}}

QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 0px;
}}

QScrollBar::handle:vertical {{
    background: {p.border_strong};
    border-radius: 5px;
    min-height: 28px;
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical,
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    height: 0px;
    border: none;
    background: transparent;
}}

QScrollBar:horizontal {{
    background: transparent;
    height: 10px;
    margin: 0px;
}}

QScrollBar::handle:horizontal {{
    background: {p.border_strong};
    border-radius: 5px;
    min-width: 28px;
}}

QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal,
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    width: 0px;
    border: none;
    background: transparent;
}}

QStatusBar {{
    background-color: {p.bg_sidebar};
    color: {p.text_secondary};
    border-top: 1px solid {p.border_subtle};
}}

QTabWidget::pane {{
    border: 1px solid {p.border_subtle};
    border-radius: 8px;
    background: {p.bg_panel};
}}

QTabBar::tab {{
    background: {p.bg_sidebar};
    color: {p.text_secondary};
    padding: 8px 14px;
    border-top-left-radius: 6px;
    border-top-right-radius: 6px;
    margin-right: 2px;
}}

QTabBar::tab:selected {{
    background: {p.bg_panel};
    color: {p.text_main};
    border-bottom: 2px solid {p.primary};
    font-weight: 600;
}}

QFrame#ModernModalCard {{
    background-color: {p.bg_panel};
    border: 1px solid {p.border_strong};
    border-radius: 16px;
}}

QWidget#ModernModalFooter {{
    background-color: {p.bg_sidebar};
    border-top: 1px solid {p.border_subtle};
    border-bottom-left-radius: 15px;
    border-bottom-right-radius: 15px;
}}

QLabel#ModernModalTitle {{
    font-size: 17px;
    font-weight: 700;
    color: {p.text_main};
}}

QLabel#ModernModalBody {{
    font-size: 13px;
    color: {p.text_secondary};
    line-height: 1.45;
}}

QFrame#ModernModalDetails {{
    background-color: {p.bg_input};
    border: 1px solid {p.border_subtle};
    border-radius: 11px;
}}

QFrame#ModernModalRowDivider {{
    background-color: {p.border_subtle};
    max-height: 1px;
    min-height: 1px;
}}

QLabel#ModernModalDiffKey {{
    color: {p.text_secondary};
    font-size: 12px;
    font-weight: 600;
}}

QLabel#ModernModalDiffOld {{
    color: {p.text_muted};
    font-size: 12px;
    background-color: {p.bg_panel};
    border: 1px solid {p.border_subtle};
    border-radius: 6px;
    padding: 3px 8px;
}}

QLabel#ModernModalDiffNew {{
    color: {p.primary};
    font-size: 12px;
    font-weight: 600;
    background-color: {diff_new_bg};
    border: 1px solid {diff_new_border};
    border-radius: 6px;
    padding: 3px 8px;
}}

QPushButton#ModalCloseButton {{
    background-color: transparent;
    border: 1px solid transparent;
    border-radius: 14px;
    padding: 0px;
}}

QPushButton#ModalCloseButton:hover {{
    background-color: {p.bg_elevated};
    border-color: {p.border_subtle};
}}

QPushButton#ModalActionButton {{
    min-width: 92px;
    min-height: 34px;
    padding: 6px 16px;
    border-radius: 8px;
    font-weight: 600;
}}

QFrame#ToastCard {{
    background-color: {p.bg_panel};
    border: 1px solid {p.border_strong};
    border-radius: 12px;
}}

QFrame#ToastCard[kind="success"] {{
    border-left: 3px solid {p.success};
}}

QFrame#ToastCard[kind="warning"] {{
    border-left: 3px solid {p.warning};
}}

QFrame#ToastCard[kind="error"] {{
    border-left: 3px solid {p.danger};
}}

QFrame#ToastCard[kind="info"] {{
    border-left: 3px solid {p.primary};
}}
"""


def apply_theme(app: QCoreApplication | None, theme_name: str = "dark") -> ThemePalette:
    """Apply the selected theme Fusion style, QPalette, QSS stylesheet, and typography."""
    palette = get_palette(theme_name)
    if isinstance(app, QApplication):
        if app.property("uis_style_set") is not True:
            app.setStyle("Fusion")
            app.setProperty("uis_style_set", True)
        app.setProperty("uis_theme", palette.name)
        families = set(QFontDatabase.families())
        font_family = "Inter" if "Inter" in families else "Segoe UI"
        app.setFont(QFont(font_family, 10))
        app.setPalette(build_qt_palette(palette))
        app.setStyleSheet(build_stylesheet(palette))
    return palette
