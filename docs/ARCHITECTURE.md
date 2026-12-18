# Universal Image Studio — Architecture Documentation

## 1. Architectural Overview

Universal Image Studio follows a layered, modular architecture with strict separation between UI presentation, application services, codec plugins, image-processing engines, async worker orchestration, and SQLite persistence.

```
┌──────────────────────────────────────────────────────────┐
│                 PySide6 Desktop UI (ui/)                 │
│  MainWindow · Sidebar · TopToolbar · Canvas · Pages      │
└───────────────────────────┬──────────────────────────────┘
                            │ signals / slots / DTOs
┌───────────────────────────▼──────────────────────────────┐
│              Application Services (services/)            │
│  Viewer · Conversion · Batch · Compression · Editor      │
│  Metadata · History                                      │
└──────────┬──────────────────────────────┬────────────────┘
           │                              │
┌──────────▼──────────────┐   ┌───────────▼────────────────┐
│ Async Workers (workers/)│   │ Storage & Settings         │
│ TaskManager · QRunnable │   │ SQLite · SettingsRepo      │
│ Progress & Cancellation │   │ HistoryRepo                │
└──────────┬──────────────┘   └────────────────────────────┘
           │
┌──────────▼───────────────────────────────────────────────┐
│        Core Model, Format Registry & Codecs              │
│  ImageDocument · FormatDetector · FormatRegistry         │
│  Codecs (Pillow, HEIF/AVIF, JXL, RAW, EXR/OIIO, SVG,     │
│          libvips, FFmpeg)                                │
│  Engines (PixelEngine, VipsEngine, ColorMetadata, Anim)  │
└──────────────────────────────────────────────────────────┘
```

## 2. Package Layout

1. `ui/` — PySide6 dark/light theme, custom vector icons, streamlined shell (`Sidebar`, `TopToolbar`, `ImageCanvas`, `ThumbnailStrip`), and 4 focused pages (`Viewer`, `Convert & Compress`, `Batch`, `Settings`).
2. `services/` — Use-case orchestration (`ViewerService`, `CodecService`, `ConversionService`, `BatchService`, `CompressionService`).
3. `core/` — Unified `ImageDocument` representation (`FrameData`, `ColorInfo`, `MetadataBundle`), domain exceptions, path utilities, and rotating logging setup.
4. `formats/` — Magic-byte `FormatDetector` and central `FormatRegistry` maintaining separate decoder and encoder capability maps.
5. `codecs/` — Isolated plugin wrappers (`pillow_codec`, `heif_avif_codec`, `jxl_codec`, `raw_codec`, `exr_oiio_codec`, `svg_codec`, `vips_codec`, `ffmpeg_codec`) probed at runtime before advertising support.
6. `engines/` — Pixel manipulation (`PixelEngine`), high-speed `pyvips` transforms (`VipsEngine`), EXIF/XMP/ICC management (`ColorMetadataEngine`), and multi-frame `AnimationEngine`.
7. `workers/` — `TaskManager` backed by `QThreadPool` with cancellation tokens, throttled progress signals, and safe error propagation.
8. `storage/` — SQLite database layer (`DatabaseManager`, `SettingsRepository`, `HistoryRepository`).

## 3. Key Design Invariants

- **Never block the Qt main thread**: File I/O, decoding, encoding, thumbnailing, and size estimation run inside worker tasks.
- **Signature-first detection**: File formats are identified from header bytes first, falling back to extension only for ambiguity resolution.
- **Verified capability reporting**: A codec is marked supported only after runtime import and library version verification succeed.
- **Atomic & validated exports**: Exports write to a temporary file in the destination directory, verify readability/dimensions via decoder validation, and atomically rename on success.
- **Unified `ImageDocument`**: Supports 8-bit, 16-bit integer, and 32-bit float pixel buffers, multi-frame animation sequences, alpha channels, ICC profiles, and EXIF/XMP metadata dictionaries.
