# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller specification for Universal Image Studio (Windows x64)."""

import pathlib
import site
from PyInstaller.utils.hooks import collect_all, collect_dynamic_libs, collect_submodules

project_root = pathlib.Path(SPECPATH).parent
src_root = project_root / "src"

datas = []
binaries = []
hiddenimports = [
    "universal_image_studio",
    "universal_image_studio.codecs.pillow_codec",
    "universal_image_studio.codecs.heif_avif_codec",
    "universal_image_studio.codecs.jxl_codec",
    "universal_image_studio.codecs.raw_codec",
    "universal_image_studio.codecs.exr_oiio_codec",
    "universal_image_studio.codecs.svg_codec",
    "universal_image_studio.codecs.vips_codec",
    "universal_image_studio.codecs.ffmpeg_codec",
    "_libvips",
    "_pillow_heif",
    "OpenEXR",
    "Imath",
]

for pkg in (
    "PIL",
    "pillow_heif",
    "pillow_avif",
    "pillow_jxl",
    "rawpy",
    "OpenImageIO",
    "pyvips",
    "resvg_py",
    "imageio_ffmpeg",
):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

# Collect top-level site-packages DLLs/PYDs shipped by pyvips-binary, pillow-heif, and pillow-jxl-plugin.libs
for sp_str in site.getsitepackages():
    sp = pathlib.Path(sp_str)
    if not sp.is_dir():
        continue
    for dll in sp.glob("libvips*.dll"):
        binaries.append((str(dll), "."))
    for dll in sp.glob("libheif*.dll"):
        binaries.append((str(dll), "."))
    for pyd in sp.glob("_libvips*.pyd"):
        binaries.append((str(pyd), "."))
    for pyd in sp.glob("_pillow_heif*.pyd"):
        binaries.append((str(pyd), "."))
    for libs_dir in sp.glob("*.libs"):
        for dll in libs_dir.glob("*.dll"):
            binaries.append((str(dll), libs_dir.name))

icon_path = project_root / "assets" / "app_icon.ico"
if icon_path.exists():
    datas.append((str(icon_path), "assets"))

png_icon_path = project_root / "assets" / "app_icon.png"
if png_icon_path.exists():
    datas.append((str(png_icon_path), "assets"))

ui_assets_dir = src_root / "universal_image_studio" / "ui" / "assets"
if ui_assets_dir.is_dir():
    datas.append((str(ui_assets_dir), "universal_image_studio/ui/assets"))

a = Analysis(
    [str(src_root / "universal_image_studio" / "main.py")],
    pathex=[str(src_root)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        "imageio",
        "pytest",
        "_pytest",
        "py",
        "pygments",
        "unittest",
        "doctest",
        "pydoc",
        "pdb",
        "tkinter",
        "PySide6.QtWebEngine",
        "PySide6.QtWebEngineCore",
        "PySide6.QtWebEngineWidgets",
        "PySide6.QtPdf",
        "PySide6.QtPdfWidgets",
        "PySide6.QtQuick",
        "PySide6.QtQuickWidgets",
        "PySide6.QtQml",
        "PySide6.QtOpenGL",
        "PySide6.QtOpenGLWidgets",
        "PySide6.QtSql",
        "PySide6.QtTest",
        "PySide6.QtMultimedia",
        "PySide6.Qt3DCore",
        "PySide6.QtVirtualKeyboard",
    ],
    noarchive=False,
)

# Prune unused indirect Qt plugins/DLLs and source header/stub files without removing any codecs or UI features.
_DROP_BINARY_FRAGMENTS = (
    "opengl32sw.dll",
    "qt6quick",
    "qt6qml",
    "qt6pdf",
    "qt6opengl",
    "qt6virtualkeyboard",
    "qtvirtualkeyboardplugin.dll",
    "qpdf.dll",
    "qdirect2d.dll",
    "qminimal.dll",
    "qtuiotouchplugin.dll",
    "qcertonlybackend.dll",
    "qopensslbackend.dll",
)
a.binaries = [
    entry
    for entry in a.binaries
    if not any(frag in entry[0].replace("\\", "/").lower() for frag in _DROP_BINARY_FRAGMENTS)
]

_DROP_DATA_EXTS = (".pyi", ".pyx", ".h", ".c", ".cpp")
a.datas = [
    entry
    for entry in a.datas
    if not entry[0].lower().endswith(_DROP_DATA_EXTS)
    and not (
        "pyside6/translations/" in entry[0].replace("\\", "/").lower()
        and not entry[0].lower().endswith("qtbase_en.qm")
    )
]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SreenilPixel",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon=str(icon_path) if icon_path.exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SreenilPixel",
)
