"""Single-image conversion service with pre-flight warnings, atomic temp files, and validation."""

from __future__ import annotations

import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from universal_image_studio.codecs.base import EncodeOptions
from universal_image_studio.core.document import ImageDocument
from universal_image_studio.core.exceptions import (
    OutputValidationError,
    OverwriteProtectedError,
    UnsupportedFormatError,
)
from universal_image_studio.formats import FormatRegistry
from universal_image_studio.services.codec_service import CodecService

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class ConversionRequest:
    source_path: Path | None
    target_format_id: str
    output_dir: Path | None = None
    output_filename: str | None = None
    options: EncodeOptions = field(default_factory=EncodeOptions)
    allow_overwrite: bool = False
    allow_animation_flatten: bool = False


@dataclass(slots=True)
class ConversionResult:
    source_path: Path | None
    output_path: Path
    target_format_id: str
    backend_name: str
    source_size_bytes: int
    output_size_bytes: int
    validated_width: int
    validated_height: int
    warnings: list[str] = field(default_factory=list)
    elapsed_ms: float = 0.0


class ConversionService:
    """Performs safe, validated, metadata-aware format conversions."""

    def __init__(self, registry: FormatRegistry, codec_service: CodecService) -> None:
        self.registry = registry
        self.codec_service = codec_service

    def analyze_warnings(
        self,
        doc: ImageDocument,
        target_format_id: str,
        options: EncodeOptions | None = None,
    ) -> list[str]:
        """Inspect source ImageDocument vs target format capabilities and emit user warnings."""
        opts = options or EncodeOptions()
        spec = self.registry.get_spec(target_format_id)
        if spec is None:
            return [f"Unknown target format '{target_format_id}'."]

        warnings: list[str] = []
        if not self.registry.can_encode(spec.format_id):
            warnings.append(f"No verified encoder is available for {spec.display_name}.")
            return warnings

        if doc.color.has_alpha and opts.preserve_alpha and not spec.supports_alpha:
            warnings.append(
                f"{spec.display_name} does not support transparency (alpha channel); transparent areas will be flattened."
            )
        if doc.is_animated and not spec.supports_animation:
            warnings.append(
                f"Source is animated ({doc.frame_count} frames), but {spec.display_name} does not support animation; only the first frame would be exported."
            )
        if (doc.color.bit_depth > 8 or doc.color.is_hdr) and not spec.supports_high_bit_depth:
            warnings.append(
                f"Source is {doc.color.bit_depth}-bit{' HDR' if doc.color.is_hdr else ''}; {spec.display_name} is 8-bit and will quantize/tone-map values."
            )
        if opts.preserve_metadata and (doc.metadata.has_exif and not spec.supports_exif):
            warnings.append(f"{spec.display_name} does not preserve EXIF metadata.")
        if opts.preserve_metadata and opts.preserve_icc and doc.color.icc_profile and not spec.supports_icc:
            warnings.append(f"{spec.display_name} does not store embedded ICC color profiles.")
        if spec.supports_lossy and not opts.lossless and (not spec.supports_lossless or opts.quality < 100):
            warnings.append(
                f"Lossy encoding enabled (quality={opts.quality}) for {spec.display_name}; minor compression artifacts may occur."
            )
        return warnings

    def resolve_output_path(self, doc: ImageDocument, request: ConversionRequest) -> Path:
        spec = self.registry.get_spec(request.target_format_id)
        if spec is None:
            raise UnsupportedFormatError(f"Unknown target format '{request.target_format_id}'")
        ext = spec.extensions[0]

        if request.output_dir is not None:
            out_dir = Path(request.output_dir)
        elif doc.source_path is not None:
            out_dir = doc.source_path.parent
        else:
            out_dir = Path.cwd()
        out_dir.mkdir(parents=True, exist_ok=True)

        if request.output_filename and request.output_filename.strip():
            stem = Path(request.output_filename.strip()).stem
        elif doc.source_path is not None:
            stem = doc.source_path.stem
        else:
            stem = "Converted Image"

        candidate = out_dir / f"{stem}{ext}"
        if doc.source_path is not None and candidate.resolve() == doc.source_path.resolve():
            if not request.allow_overwrite:
                raise OverwriteProtectedError(
                    f"Refusing to overwrite source image '{doc.source_path.name}' without explicit confirmation."
                )
        if candidate.exists() and not request.allow_overwrite:
            raise OverwriteProtectedError(
                f"Target file already exists: '{candidate.name}'. Enable overwrite or pick another filename."
            )
        return candidate

    def convert_document(
        self,
        doc: ImageDocument,
        request: ConversionRequest,
        *,
        progress_cb: Callable[[int, str], None] | None = None,
    ) -> ConversionResult:
        t0 = time.perf_counter()
        target_fid = request.target_format_id.lower()
        spec = self.registry.get_spec(target_fid)
        if spec is None or not self.registry.can_encode(target_fid):
            raise UnsupportedFormatError(f"No verified encoder installed for '{target_fid}'")

        warnings = self.analyze_warnings(doc, target_fid, request.options)
        if doc.is_animated and not spec.supports_animation and not request.allow_animation_flatten:
            raise UnsupportedFormatError(
                f"Source image is animated ({doc.frame_count} frames) and target {spec.display_name} does not support animation. "
                "Confirm animation flattening or choose WebP, AVIF, PNG, or GIF."
            )

        if progress_cb:
            progress_cb(15, "Resolving output path...")
        final_path = self.resolve_output_path(doc, request)

        # Write to temporary file inside destination directory, validate, then atomically replace
        temp_name = f".uis_tmp_{uuid.uuid4().hex}{spec.extensions[0]}"
        temp_path = final_path.parent / temp_name

        try:
            if progress_cb:
                progress_cb(45, f"Encoding {spec.display_name}...")
            backend_name = self.codec_service.encode_document(
                doc, temp_path, target_fid, options=request.options
            )

            if progress_cb:
                progress_cb(80, "Validating exported file...")
            self._validate_output(temp_path, target_fid, doc.width, doc.height)

            os.replace(temp_path, final_path)
            if progress_cb:
                progress_cb(100, f"Exported {final_path.name}")
        except Exception:
            if temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
            raise

        elapsed = (time.perf_counter() - t0) * 1000.0
        return ConversionResult(
            source_path=doc.source_path,
            output_path=final_path,
            target_format_id=target_fid,
            backend_name=backend_name,
            source_size_bytes=doc.file_size_bytes,
            output_size_bytes=final_path.stat().st_size,
            validated_width=doc.width,
            validated_height=doc.height,
            warnings=warnings,
            elapsed_ms=elapsed,
        )

    def convert_file(
        self,
        source_path: Path,
        request: ConversionRequest,
        *,
        progress_cb: Callable[[int, str], None] | None = None,
    ) -> ConversionResult:
        if progress_cb:
            progress_cb(5, f"Decoding {source_path.name}...")
        doc = self.codec_service.decode_file(source_path)
        return self.convert_document(doc, request, progress_cb=progress_cb)

    def _validate_output(
        self,
        output_path: Path,
        expected_format_id: str,
        expected_width: int,
        expected_height: int,
    ) -> None:
        if not output_path.exists() or output_path.stat().st_size == 0:
            raise OutputValidationError("Exported file is missing or empty.")
        try:
            verified = self.codec_service.decode_file(output_path)
        except Exception as exc:
            raise OutputValidationError(f"Exported file failed readability check: {exc}") from exc

        if verified.width != expected_width or verified.height != expected_height:
            raise OutputValidationError(
                f"Dimension mismatch after export: expected {expected_width}x{expected_height}, "
                f"got {verified.width}x{verified.height}."
            )
        if verified.format_id != expected_format_id:
            raise OutputValidationError(
                f"Output signature mismatch: expected {expected_format_id}, got {verified.format_id}."
            )
