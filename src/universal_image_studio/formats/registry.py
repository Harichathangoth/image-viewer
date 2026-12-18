"""Central format capability registry keeping decoder and encoder capabilities strictly separate."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from .models import BackendCapability, FormatDiagnostics, FormatSpec

# Canonical catalog of known image formats
BUILTIN_FORMATS: tuple[FormatSpec, ...] = (
    FormatSpec(
        format_id="png",
        display_name="PNG",
        extensions=(".png", ".apng"),
        mime_types=("image/png", "image/apng"),
        supports_alpha=True,
        supports_animation=True,
        supports_lossless=True,
        supports_lossy=False,
        supports_icc=True,
        supports_exif=True,
        supports_xmp=True,
        supports_high_bit_depth=True,
    ),
    FormatSpec(
        format_id="jpeg",
        display_name="JPEG",
        extensions=(".jpg", ".jpeg", ".jpe"),
        mime_types=("image/jpeg",),
        supports_alpha=False,
        supports_animation=False,
        supports_lossless=False,
        supports_lossy=True,
        supports_icc=True,
        supports_exif=True,
        supports_xmp=True,
    ),
    FormatSpec(
        format_id="webp",
        display_name="WebP",
        extensions=(".webp",),
        mime_types=("image/webp",),
        supports_alpha=True,
        supports_animation=True,
        supports_lossless=True,
        supports_lossy=True,
        supports_icc=True,
        supports_exif=True,
        supports_xmp=True,
    ),
    FormatSpec(
        format_id="avif",
        display_name="AVIF",
        extensions=(".avif",),
        mime_types=("image/avif",),
        supports_alpha=True,
        supports_animation=True,
        supports_lossless=True,
        supports_lossy=True,
        supports_icc=True,
        supports_exif=True,
        supports_xmp=True,
        supports_high_bit_depth=True,
    ),
    FormatSpec(
        format_id="heic",
        display_name="HEIC / HEIF",
        extensions=(".heic", ".heif", ".hif"),
        mime_types=("image/heic", "image/heif"),
        supports_alpha=True,
        supports_animation=False,
        supports_lossless=True,
        supports_lossy=True,
        supports_icc=True,
        supports_exif=True,
        supports_xmp=True,
        supports_high_bit_depth=True,
    ),
    FormatSpec(
        format_id="jxl",
        display_name="JPEG XL",
        extensions=(".jxl",),
        mime_types=("image/jxl",),
        supports_alpha=True,
        supports_animation=True,
        supports_lossless=True,
        supports_lossy=True,
        supports_icc=True,
        supports_exif=True,
        supports_xmp=True,
        supports_high_bit_depth=True,
    ),
    FormatSpec(
        format_id="jp2",
        display_name="JPEG 2000",
        extensions=(".jp2", ".j2k", ".jpf", ".jpx"),
        mime_types=("image/jp2",),
        supports_alpha=True,
        supports_animation=False,
        supports_lossless=True,
        supports_lossy=True,
        supports_icc=True,
        supports_high_bit_depth=True,
    ),
    FormatSpec(
        format_id="tiff",
        display_name="TIFF",
        extensions=(".tif", ".tiff"),
        mime_types=("image/tiff",),
        supports_alpha=True,
        supports_animation=False,
        supports_lossless=True,
        supports_lossy=True,
        supports_icc=True,
        supports_exif=True,
        supports_xmp=True,
        supports_high_bit_depth=True,
    ),
    FormatSpec(
        format_id="gif",
        display_name="GIF",
        extensions=(".gif",),
        mime_types=("image/gif",),
        supports_alpha=True,
        supports_animation=True,
        supports_lossless=True,
        supports_lossy=False,
    ),
    FormatSpec(
        format_id="bmp",
        display_name="BMP",
        extensions=(".bmp", ".dib"),
        mime_types=("image/bmp",),
        supports_alpha=True,
        supports_animation=False,
        supports_lossless=True,
    ),
    FormatSpec(
        format_id="ico",
        display_name="ICO",
        extensions=(".ico",),
        mime_types=("image/x-icon",),
        supports_alpha=True,
        supports_lossless=True,
    ),
    FormatSpec(
        format_id="svg",
        display_name="SVG",
        extensions=(".svg", ".svgz"),
        mime_types=("image/svg+xml",),
        supports_alpha=True,
        supports_lossless=True,
        is_vector=True,
    ),
    FormatSpec(
        format_id="raw",
        display_name="Camera RAW",
        extensions=(".dng", ".cr2", ".cr3", ".nef", ".arw", ".raf", ".orf", ".rw2", ".pef", ".srw"),
        mime_types=("image/x-dcraw",),
        supports_alpha=False,
        supports_lossless=True,
        supports_icc=True,
        supports_exif=True,
        supports_high_bit_depth=True,
        is_raw=True,
    ),
    FormatSpec(
        format_id="exr",
        display_name="OpenEXR",
        extensions=(".exr",),
        mime_types=("image/x-exr",),
        supports_alpha=True,
        supports_lossless=True,
        supports_lossy=True,
        supports_high_bit_depth=True,
    ),
    FormatSpec(
        format_id="hdr",
        display_name="Radiance HDR",
        extensions=(".hdr",),
        mime_types=("image/vnd.radiance",),
        supports_alpha=False,
        supports_high_bit_depth=True,
    ),
    FormatSpec(
        format_id="tga",
        display_name="TGA",
        extensions=(".tga",),
        mime_types=("image/x-tga",),
        supports_alpha=True,
        supports_lossless=True,
    ),
    FormatSpec(
        format_id="psd",
        display_name="Photoshop PSD",
        extensions=(".psd",),
        mime_types=("image/vnd.adobe.photoshop",),
        supports_alpha=True,
        supports_icc=True,
    ),
    FormatSpec(
        format_id="ppm",
        display_name="Netpbm (PPM/PGM/PBM)",
        extensions=(".ppm", ".pgm", ".pbm"),
        mime_types=("image/x-portable-pixmap",),
        supports_lossless=True,
    ),
)


class FormatRegistry:
    """Central registry tracking verified decoder and encoder plugins separately."""

    def __init__(self, specs: tuple[FormatSpec, ...] = BUILTIN_FORMATS) -> None:
        self._specs: dict[str, FormatSpec] = {s.format_id: s for s in specs}
        self._decoders: dict[str, list[tuple[BackendCapability, Any]]] = {}
        self._encoders: dict[str, list[tuple[BackendCapability, Any]]] = {}

    def register_spec(self, spec: FormatSpec) -> None:
        self._specs[spec.format_id] = spec

    def get_spec(self, format_id: str) -> FormatSpec | None:
        return self._specs.get(format_id.lower())

    def list_specs(self) -> list[FormatSpec]:
        return list(self._specs.values())

    def register_decoder(self, capability: BackendCapability, handler: Any) -> None:
        fid = capability.format_id.lower()
        entries = self._decoders.setdefault(fid, [])
        entries.append((capability, handler))
        entries.sort(key=lambda item: item[0].priority)

    def register_encoder(self, capability: BackendCapability, handler: Any) -> None:
        fid = capability.format_id.lower()
        entries = self._encoders.setdefault(fid, [])
        entries.append((capability, handler))
        entries.sort(key=lambda item: item[0].priority)

    def can_decode(self, format_id: str) -> bool:
        return bool(self._decoders.get(format_id.lower()))

    def can_encode(self, format_id: str) -> bool:
        return bool(self._encoders.get(format_id.lower()))

    def get_decoders(self, format_id: str) -> list[tuple[BackendCapability, Any]]:
        return list(self._decoders.get(format_id.lower(), ()))

    def get_encoders(self, format_id: str) -> list[tuple[BackendCapability, Any]]:
        return list(self._encoders.get(format_id.lower(), ()))

    def supported_decode_formats(self) -> list[FormatSpec]:
        return [s for fid, s in self._specs.items() if self.can_decode(fid)]

    def supported_encode_formats(self) -> list[FormatSpec]:
        return [s for fid, s in self._specs.items() if self.can_encode(fid)]

    def supported_decode_extensions(self) -> set[str]:
        exts: set[str] = set()
        for spec in self.supported_decode_formats():
            exts.update(spec.extensions)
        return exts

    def get_diagnostics(self) -> list[FormatDiagnostics]:
        rows: list[FormatDiagnostics] = []
        for fid, spec in self._specs.items():
            decs = tuple(cap for cap, _ in self._decoders.get(fid, ()))
            encs = tuple(cap for cap, _ in self._encoders.get(fid, ()))
            rows.append(FormatDiagnostics(spec=spec, decoders=decs, encoders=encs))
        return rows

    def build_summary_text(self) -> str:
        dec_names = [s.display_name for s in self.supported_decode_formats()]
        enc_names = [s.display_name for s in self.supported_encode_formats()]
        return (
            f"Verified Decoders ({len(dec_names)}): {', '.join(dec_names) or 'None'}\n\n"
            f"Verified Encoders ({len(enc_names)}): {', '.join(enc_names) or 'None'}"
        )
