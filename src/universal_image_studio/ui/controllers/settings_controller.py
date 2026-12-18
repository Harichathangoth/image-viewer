"""Controller for application Settings, change detection, Windows shell integration, and codec modal."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtWidgets import QFileDialog, QWidget

from universal_image_studio.core.windows_shell import (
    is_open_with_registered,
    register_open_with,
    unregister_open_with,
)
from universal_image_studio.formats import FormatRegistry
from universal_image_studio.storage import AppSettings, SettingsRepository
from universal_image_studio.ui.components import ModernModal, SupportedCodecsDialog, ToastManager
from universal_image_studio.ui.pages import BatchPage, ConvertCompressPage, SettingsPage
from universal_image_studio.version import APP_NAME


def _yes_no(val: bool) -> str:
    return "Yes" if val else "No"


def _folder_label(path_str: str) -> str:
    return path_str.strip() or "Same folder as source"


def _diff_settings(old: AppSettings, new: AppSettings) -> list[tuple[str, str, str]]:
    """Return (label, old_value, new_value) tuples only where two AppSettings states differ."""
    fields = (
        ("Theme", old.theme.title(), new.theme.title(), old.theme != new.theme),
        (
            "Default Export Folder",
            _folder_label(old.default_output_dir),
            _folder_label(new.default_output_dir),
            old.default_output_dir != new.default_output_dir,
        ),
        (
            "Default Quality",
            str(old.default_quality),
            str(new.default_quality),
            old.default_quality != new.default_quality,
        ),
        (
            "Preserve EXIF / XMP",
            _yes_no(old.preserve_metadata),
            _yes_no(new.preserve_metadata),
            old.preserve_metadata != new.preserve_metadata,
        ),
        (
            "Preserve ICC Profiles",
            _yes_no(old.preserve_icc),
            _yes_no(new.preserve_icc),
            old.preserve_icc != new.preserve_icc,
        ),
        (
            "Warn Before Overwrite",
            _yes_no(old.confirm_overwrite),
            _yes_no(new.confirm_overwrite),
            old.confirm_overwrite != new.confirm_overwrite,
        ),
    )
    return [(label, old_val, new_val) for label, old_val, new_val, changed in fields if changed]


class SettingsController(QObject):
    """Coordinates preference persistence, diff confirmation modals, and Windows shell menu."""

    theme_requested = Signal(str)
    status_message = Signal(str)

    def __init__(
        self,
        *,
        host: QWidget,
        settings_page: SettingsPage,
        convert_page: ConvertCompressPage,
        batch_page: BatchPage,
        settings_repo: SettingsRepository,
        registry: FormatRegistry,
        toast: ToastManager,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._host = host
        self._page = settings_page
        self._convert_page = convert_page
        self._batch_page = batch_page
        self._repo = settings_repo
        self._registry = registry
        self._toast = toast
        self._settings = self._repo.load()

        self._connect_signals()
        self.apply_loaded_settings()

    @property
    def current_settings(self) -> AppSettings:
        return self._settings

    def _connect_signals(self) -> None:
        p = self._page
        p.save_settings_clicked.connect(self.save_settings)
        p.reset_defaults_clicked.connect(self.reset_to_defaults)
        p.settings_modified.connect(self._sync_action_states)
        p.browse_default_output_clicked.connect(self._browse_default_output_dir)
        p.theme_changed.connect(self.theme_requested)
        p.register_open_with_clicked.connect(self._register_open_with)
        p.unregister_open_with_clicked.connect(self._unregister_open_with)
        p.show_codecs_clicked.connect(self.show_supported_codecs)

    def apply_loaded_settings(self) -> None:
        s = self._settings
        sp = self._page
        sp.suppress_change_signals(True)
        try:
            sp.theme_combo.setCurrentText(s.theme)
            sp.default_output_edit.setText(s.default_output_dir)
            sp.default_quality_slider.setValue(s.default_quality)
            sp.preserve_metadata_check.setChecked(s.preserve_metadata)
            sp.preserve_icc_check.setChecked(s.preserve_icc)
            sp.confirm_overwrite_check.setChecked(s.confirm_overwrite)
        finally:
            sp.suppress_change_signals(False)
        self._sync_action_states()

        self._convert_page.output_dir_edit.setText(s.default_output_dir)
        self._batch_page.output_dir_edit.setText(s.default_output_dir)
        self._convert_page.quality_slider.setValue(s.default_quality)
        self._batch_page.quality_slider.setValue(s.default_quality)
        self._convert_page.preserve_meta_check.setChecked(s.preserve_metadata)
        self._batch_page.preserve_meta_check.setChecked(s.preserve_metadata)
        self._convert_page.overwrite_check.setChecked(not s.confirm_overwrite)
        self.refresh_shell_status()

    def _draft_settings(self) -> AppSettings:
        sp = self._page
        return AppSettings(
            theme=sp.theme_combo.currentText(),
            default_output_dir=sp.default_output_edit.text().strip(),
            default_quality=sp.default_quality_slider.value(),
            preserve_metadata=sp.preserve_metadata_check.isChecked(),
            preserve_icc=sp.preserve_icc_check.isChecked(),
            confirm_overwrite=sp.confirm_overwrite_check.isChecked(),
        )

    def compute_changes(self) -> list[tuple[str, str, str]]:
        """Return (label, old_value, new_value) tuples only for modified settings."""
        return _diff_settings(self._settings, self._draft_settings())

    def compute_reset_changes(self) -> list[tuple[str, str, str]]:
        """Return (label, current_value, default_value) tuples for settings differing from defaults."""
        return _diff_settings(self._draft_settings(), AppSettings())

    def _sync_action_states(self) -> None:
        self._page.set_save_enabled(bool(self.compute_changes()))
        self._page.set_reset_enabled(bool(self.compute_reset_changes()))

    def refresh_shell_status(self) -> None:
        try:
            registered = is_open_with_registered()
            self._page.shell_status_label.setText(
                "Registered in Windows 'Open with' menu (HKCU)."
                if registered
                else "Not registered in Windows 'Open with' menu yet."
            )
        except Exception:
            self._page.shell_status_label.setText("Windows shell check unavailable.")

    def _register_open_with(self) -> None:
        try:
            register_open_with()
            self.refresh_shell_status()
            self.status_message.emit(f"Registered {APP_NAME} in Windows 'Open with'.")
            self._toast.success("Windows Explorer Updated", f"Added {APP_NAME} to 'Open with'.")
        except Exception as exc:
            ModernModal.warning(self._host, "Registration Failed", str(exc))

    def _unregister_open_with(self) -> None:
        try:
            unregister_open_with()
            self.refresh_shell_status()
            self.status_message.emit(f"Unregistered {APP_NAME} from Windows 'Open with'.")
            self._toast.info("Windows Explorer Updated", f"Removed {APP_NAME} from 'Open with'.")
        except Exception as exc:
            ModernModal.warning(self._host, "Unregister Failed", str(exc))

    def _browse_default_output_dir(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self._host,
            "Select Default Output Folder",
            self._page.default_output_edit.text() or str(Path.home()),
        )
        if folder:
            self._page.default_output_edit.setText(folder)

    def save_settings(self) -> None:
        changes = self.compute_changes()
        if not changes:
            self._page.set_save_enabled(False)
            return

        count = len(changes)
        noun = "setting" if count == 1 else "settings"
        if not ModernModal.confirm(
            self._host,
            "Save Updated Settings",
            f"Apply {count} changed {noun} below?",
            changes=changes,
            confirm_text="Save Changes",
            cancel_text="Cancel",
        ):
            self.status_message.emit("Settings save cancelled.")
            return

        new_settings = self._draft_settings()
        self._settings = new_settings
        self._repo.save(new_settings)
        self.theme_requested.emit(new_settings.theme)
        self.apply_loaded_settings()
        self.status_message.emit("Settings saved.")

        ModernModal.success(
            self._host,
            "Settings Saved",
            f"{count} updated {noun} saved successfully.",
        )

    def reset_to_defaults(self) -> None:
        diffs = self.compute_reset_changes()
        if not diffs:
            self._sync_action_states()
            return

        count = len(diffs)
        noun = "setting" if count == 1 else "settings"
        if not ModernModal.confirm(
            self._host,
            "Reset to Default Settings",
            f"Restore {count} modified {noun} back to defaults?",
            changes=diffs,
            confirm_text="Reset to Defaults",
            cancel_text="Cancel",
            danger=True,
        ):
            return

        defaults = AppSettings()
        self._settings = defaults
        self._repo.save(defaults)
        self.theme_requested.emit(defaults.theme)
        self.apply_loaded_settings()
        self.status_message.emit("Settings reset to defaults.")

        ModernModal.success(
            self._host,
            "Defaults Restored",
            f"{count} {noun} restored to default values.",
        )

    def show_supported_codecs(self) -> None:
        SupportedCodecsDialog(self._registry, parent=self._host).exec()
