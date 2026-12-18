# Sreenil Pixel

**Sreenil Pixel** is a fast, offline-capable Windows desktop image viewer, format converter, compressor, and batch processor built with Python 3.12+ and PySide6.

## Key Capabilities

- **Modern & Professional Formats**: Runtime-verified decoding and encoding across PNG, JPEG, WebP, AVIF, HEIC/HEIF, JPEG XL, JPEG 2000, TIFF, BMP, GIF, SVG/SVGZ, OpenEXR, Camera RAW (LibRaw), and animated sequences (GIF, WebP, AVIF, APNG).
- **Clean Workspaces**: Viewer (with Photos-style Quick View & folder filmstrip), unified Convert & Compress (with live Before/After split and size estimate), Batch Converter, and Settings.
- **Signature-Based Format Detection**: Magic-byte inspection ensures files are identified by actual container/header content rather than filename extensions alone.
- **Non-Blocking Asynchronous Workers**: Decoding, thumbnail generation, compression estimation, and batch conversion run off the UI thread with cancellation and progress reporting.
- **Safe Atomic Writes**: Exports write to temporary files, validate output integrity, preserve metadata/ICC profiles where supported, and protect against accidental overwrites.

## Quick Start (Windows)

```powershell
# 1. Create virtual environment with Python 3.12+ and install dependencies
.\scripts\setup_env.ps1

# 2. Launch from source
.venv\Scripts\python.exe -m universal_image_studio

# 3. Build Windows executable & installer
.\scripts\build_exe.ps1
.\scripts\build_installer.ps1
```

## Code Signing Policy

Free code signing on Windows provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/).

See [SignPath Setup Guide](docs/CODE_SIGNING_SIGNPATH.md) for release signing configuration.

## Documentation

- [Architecture Overview](docs/ARCHITECTURE.md)
- [Native Dependencies & Codec Setup](docs/NATIVE_DEPENDENCIES.md)
- [Supported Formats Matrix](docs/SUPPORTED_FORMATS.md)
- [SignPath Code Signing Setup](docs/CODE_SIGNING_SIGNPATH.md)
