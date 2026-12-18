# Native Dependencies & Codec Installation Guide (Windows)

Universal Image Studio relies on native C/C++/Rust image libraries. On Windows x86_64 with Python 3.12+, prebuilt wheels bundle the required native DLLs inside the virtual environment so the application works completely offline without manual PATH configuration.

## Bundled Native Libraries

| Capability | Native Library | Python Binding | Notes |
|---|---|---|---|
| Desktop UI | Qt 6 | `PySide6` | Bundles Qt6Core, Qt6Gui, Qt6Widgets, Qt6Svg |
| Common Raster & JPEG 2000 | libjpeg-turbo, libpng, libtiff, libwebp, OpenJPEG | `Pillow` | OpenJPEG (`libopenjp2`) handles `.jp2` / `.j2k` |
| HEIF / HEIC | `libheif` (x265 / aom / dav1d) | `pillow-heif` | Bundles `libheif.dll` |
| AVIF | `libavif` | `pillow-avif-plugin` | Bundles `libavif.dll` (and/or `libheif` AVIF) |
| JPEG XL | `libjxl` | `pillow-jxl-plugin` | Bundles `libjxl.dll` |
| Camera RAW | `LibRaw` | `rawpy` | Bundles `libraw.dll` for CR2/CR3/NEF/ARW/DNG/RAF/ORF/RW2 |
| High-Perf Processing | `libvips` | `pyvips` + `pyvips-binary` | `pyvips-binary` bundles `libvips-42.dll` and dependencies |
| OpenEXR | `OpenEXR` / `Imath` | `OpenEXR` | Bundles OpenEXR C++ extension |
| Professional Formats | `OpenImageIO` | `OpenImageIO` | Bundles OIIO DLLs (EXR, HDR, DPX, TGA, TIFF, PSD read) |
| Extra Scientific Codecs | Blosc, ZFP, JPEG-LS, etc. | `imagecodecs` | Optional fallback codec bridge |
| SVG Vector Rasterizer | `resvg` (Rust) | `resvg-py` | High-fidelity static SVG / SVGZ rendering |
| Animation / Media | `FFmpeg` | `imageio-ffmpeg` | Bundles `ffmpeg-win-x86_64.exe` |

## Installation via `uv` (Recommended)

```powershell
uv venv .venv --python 3.12
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
```

## Troubleshooting Native DLL Loading on Windows

1. **libvips (`pyvips`)**: Ensure `pyvips-binary` is installed in the same virtual environment as `pyvips`. If using a custom system `libvips` build, add its `bin\` directory to `PATH` or `os.add_dll_directory(...)`.
2. **PyInstaller Packaging**: Hidden imports and binary DLL directories for `pyvips-binary`, `pillow_heif`, `pillow_avif`, `pillow_jxl`, `rawpy`, `OpenImageIO`, `resvg_py`, and `imageio_ffmpeg` are explicitly collected in `scripts/universal_image_studio.spec`.
3. **Runtime Diagnostics**: Open **Settings -> Codec Diagnostics** inside the app to inspect exact loaded native library versions and verified decoder/encoder capabilities.
