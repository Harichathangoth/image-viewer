# Supported Formats Matrix

All format claims below correspond to runtime-verified decoders and encoders probed at startup via `universal_image_studio.codecs.bootstrap_registry()`.

| Format | Extensions | Decode | Encode | Alpha | Animation | High Bit Depth / HDR | Metadata (EXIF/ICC) | Primary Backend |
|---|---|---|---|---|---|---|---|---|
| **PNG / APNG** | `.png`, `.apng` | Yes | Yes | Yes | Yes | 16-bit | Yes | Pillow / libvips |
| **JPEG** | `.jpg`, `.jpeg`, `.jpe` | Yes | Yes | No | No | 8-bit | Yes | Pillow / libvips |
| **WebP** | `.webp` | Yes | Yes | Yes | Yes | 8-bit | Yes | Pillow (`libwebp`) / libvips |
| **AVIF** | `.avif` | Yes | Yes | Yes | Yes | 8/10/12-bit | Yes | `pillow-avif` (`libavif`) / libvips |
| **HEIC / HEIF** | `.heic`, `.heif`, `.hif` | Yes | Yes | Yes | No | 8/10-bit | Yes | `pillow-heif` (`libheif`) / libvips |
| **JPEG XL** | `.jxl` | Yes | Yes | Yes | Yes | 8/16-bit | Yes | `pillow-jxl` (`libjxl`) / libvips |
| **JPEG 2000** | `.jp2`, `.j2k`, `.jpf`, `.jpx` | Yes | Yes | Yes | No | 8/16-bit | ICC | Pillow (`OpenJPEG`) |
| **TIFF** | `.tif`, `.tiff` | Yes | Yes | Yes | No | 8/16/32-bit | Yes | Pillow / OIIO / libvips |
| **OpenEXR** | `.exr` | Yes | Yes | Yes | No | 32-bit Float HDR | Codec attrs | OpenImageIO / OpenEXR |
| **Radiance HDR** | `.hdr` | Yes | Yes | No | No | 32-bit Float HDR | Codec attrs | OpenImageIO |
| **Camera RAW** | `.dng`, `.cr2`, `.cr3`, `.nef`, `.arw`, `.raf`, `.orf`, `.rw2`, `.pef`, `.srw` | Yes | **No** | No | No | 8/16-bit | Tags | `rawpy` (`LibRaw`) |
| **SVG / SVGZ** | `.svg`, `.svgz` | Yes | **No** | Yes | Static | Vector raster | No | `resvg-py` (`resvg`) |
| **GIF** | `.gif` | Yes | Yes | Yes | Yes | 8-bit palette | No | Pillow / FFmpeg |
| **BMP** | `.bmp`, `.dib` | Yes | Yes | Yes | No | 8-bit | No | Pillow |
| **ICO** | `.ico` | Yes | Yes | Yes | No | 8-bit | No | Pillow |
| **TGA** | `.tga` | Yes | Yes | Yes | No | 8-bit | No | Pillow / OIIO |
| **PSD** | `.psd` | Yes | **No** | Yes | No | 8-bit | ICC | Pillow / OIIO |
| **Netpbm** | `.ppm`, `.pgm`, `.pbm` | Yes | Yes | No | No | 8-bit | No | Pillow |

## Unsupported / Decode-Only Notes

- **Camera RAW (`CR2`, `CR3`, `NEF`, `ARW`, `DNG`, etc.)**: Decode-only by design (`LibRaw` does not encode camera RAW sensor data). Convert to PNG, TIFF, JPEG XL, AVIF, or OpenEXR for export.
- **SVG / SVGZ**: Rasterization decode-only via `resvg`. Exporting raster edits outputs raster formats (PNG, WebP, etc.).
- **PSD**: Read-only flattened composite decoding.
