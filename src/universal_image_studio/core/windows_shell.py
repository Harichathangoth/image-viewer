"""Windows File Explorer 'Open with' and Default Apps per-user registration helper."""

from __future__ import annotations

import ctypes
import sys
from pathlib import Path

from universal_image_studio.formats.registry import BUILTIN_FORMATS
from universal_image_studio.version import APP_NAME

_APP_EXE_NAME = "SreenilPixel.exe"
_PROG_ID = "SreenilPixel.ImageFile"
_DIST_FOLDER = "SreenilPixel"
_EXTRA_SHELL_EXTENSIONS = (".jfif", ".avifs", ".j2c", ".cur")


def get_supported_shell_extensions() -> list[str]:
    """Return sorted unique image extensions for Windows 'Open with' registration."""
    exts: set[str] = set(_EXTRA_SHELL_EXTENSIONS)
    for spec in BUILTIN_FORMATS:
        exts.update(ext.lower() for ext in spec.extensions)
    return sorted(exts)


def resolve_launch_command() -> tuple[str, str]:
    """Return (command_line, icon_path) for launching Sreenil Pixel from Windows shell."""
    if getattr(sys, "frozen", False):
        exe = Path(sys.executable).resolve()
        return f'"{exe}" "%1"', f'"{exe}",0'

    repo_root = Path(__file__).resolve().parents[3]
    built_exe = repo_root / "dist" / _DIST_FOLDER / _APP_EXE_NAME
    if built_exe.is_file():
        return f'"{built_exe}" "%1"', f'"{built_exe}",0'

    py_exe = Path(sys.executable).resolve()
    pythonw = py_exe.with_name("pythonw.exe")
    launcher = pythonw if pythonw.exists() else py_exe
    repo_icon = repo_root / "assets" / "app_icon.ico"
    icon_ref = f'"{repo_icon}",0' if repo_icon.exists() else f'"{launcher}",0'
    return f'"{launcher}" -m universal_image_studio "%1"', icon_ref


def register_open_with(
    command_line: str | None = None,
    icon_ref: str | None = None,
    extensions: list[str] | None = None,
) -> None:
    """Register Universal Image Studio in HKCU for Explorer right-click, 'Open with', and Default Apps."""
    import winreg

    cmd, icon = resolve_launch_command()
    if command_line is not None:
        cmd = command_line
    if icon_ref is not None:
        icon = icon_ref
    exts = extensions if extensions is not None else get_supported_shell_extensions()

    hkcu = winreg.HKEY_CURRENT_USER

    # 1. ProgID for Default Apps
    prog_base = rf"Software\Classes\{_PROG_ID}"
    with winreg.CreateKey(hkcu, prog_base) as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, f"{APP_NAME} Image")
    with winreg.CreateKey(hkcu, rf"{prog_base}\DefaultIcon") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, icon)
    with winreg.CreateKey(hkcu, rf"{prog_base}\shell\open\command") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)

    # 2. Applications\<exe> for Explorer "Open with" menu
    app_base = rf"Software\Classes\Applications\{_APP_EXE_NAME}"
    with winreg.CreateKey(hkcu, app_base) as k:
        winreg.SetValueEx(k, "FriendlyAppName", 0, winreg.REG_SZ, APP_NAME)
    with winreg.CreateKey(hkcu, rf"{app_base}\DefaultIcon") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, icon)
    with winreg.CreateKey(hkcu, rf"{app_base}\shell\open") as k:
        winreg.SetValueEx(k, "FriendlyAppName", 0, winreg.REG_SZ, APP_NAME)
    with winreg.CreateKey(hkcu, rf"{app_base}\shell\open\command") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)

    with winreg.CreateKey(hkcu, rf"{app_base}\SupportedTypes") as st_key:
        for ext in exts:
            winreg.SetValueEx(st_key, ext, 0, winreg.REG_SZ, "")

    # 3. Direct right-click context menu entry for all Windows-recognized image files
    sfa_base = r"Software\Classes\SystemFileAssociations\image\shell\SreenilPixel"
    with winreg.CreateKey(hkcu, sfa_base) as k:
        winreg.SetValueEx(k, "MUIVerb", 0, winreg.REG_SZ, f"Open with {APP_NAME}")
        winreg.SetValueEx(k, "Icon", 0, winreg.REG_SZ, icon)
    with winreg.CreateKey(hkcu, rf"{sfa_base}\command") as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, cmd)

    # 4. OpenWithProgids + Default Apps Capabilities per extension
    for ext in exts:
        with winreg.CreateKey(hkcu, rf"Software\Classes\{ext}\OpenWithProgids") as owp:
            winreg.SetValueEx(owp, _PROG_ID, 0, winreg.REG_NONE, b"")

    cap_base = r"Software\SreenilPixel\Capabilities"
    with winreg.CreateKey(hkcu, cap_base) as k:
        winreg.SetValueEx(k, "ApplicationName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(
            k,
            "ApplicationDescription",
            0,
            winreg.REG_SZ,
            "Fast image viewer, format converter, compressor, and editor.",
        )
    with winreg.CreateKey(hkcu, rf"{cap_base}\FileAssociations") as fa:
        for ext in exts:
            winreg.SetValueEx(fa, ext, 0, winreg.REG_SZ, _PROG_ID)

    with winreg.CreateKey(hkcu, r"Software\RegisteredApplications") as ra:
        winreg.SetValueEx(ra, APP_NAME, 0, winreg.REG_SZ, cap_base)

    _notify_shell_associations_changed()


def unregister_open_with(extensions: list[str] | None = None) -> None:
    """Remove per-user Windows 'Open with' registration entries cleanly."""
    import winreg

    exts = extensions if extensions is not None else get_supported_shell_extensions()
    hkcu = winreg.HKEY_CURRENT_USER

    try:
        with winreg.OpenKey(hkcu, r"Software\RegisteredApplications", 0, winreg.KEY_SET_VALUE) as ra:
            winreg.DeleteValue(ra, APP_NAME)
    except OSError:
        pass

    for ext in exts:
        try:
            with winreg.OpenKey(
                hkcu, rf"Software\Classes\{ext}\OpenWithProgids", 0, winreg.KEY_SET_VALUE
            ) as owp:
                winreg.DeleteValue(owp, _PROG_ID)
        except OSError:
            pass

    for root_subkey in (
        r"Software\Classes\SystemFileAssociations\image\shell\SreenilPixel",
        r"Software\Classes\SystemFileAssociations\image\shell\UniversalImageStudio",
        rf"Software\Classes\Applications\{_APP_EXE_NAME}",
        r"Software\Classes\Applications\UniversalImageStudio.exe",
        rf"Software\Classes\{_PROG_ID}",
        r"Software\Classes\UniversalImageStudio.ImageFile",
        r"Software\SreenilPixel",
        r"Software\UniversalImageStudio",
    ):
        _delete_key_tree(hkcu, root_subkey)

    _notify_shell_associations_changed()


def is_open_with_registered() -> bool:
    """Return True if the HKCU Applications entry exists."""
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            rf"Software\Classes\Applications\{_APP_EXE_NAME}\shell\open\command",
        ):
            return True
    except OSError:
        return False


def _delete_key_tree(root: int, subkey: str) -> None:
    import winreg

    try:
        with winreg.OpenKey(root, subkey, 0, winreg.KEY_ALL_ACCESS) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                    _delete_key_tree(root, f"{subkey}\\{child}")
                except OSError:
                    break
        winreg.DeleteKey(root, subkey)
    except OSError:
        pass


def _notify_shell_associations_changed() -> None:
    try:
        ctypes.windll.shell32.SHChangeNotify(0x08000000, 0x0000, None, None)
    except Exception:
        pass
