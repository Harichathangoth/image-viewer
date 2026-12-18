"""Image compression estimation and before/after comparison service."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from universal_image_studio.codecs.base import EncodeOptions
from universal_image_studio.core.document import ImageDocument
from universal_image_studio.services.codec_service import CodecService
from universal_image_studio.services.conversion_service import (
    ConversionRequest,
    ConversionResult,
    ConversionService,
)


@dataclass(slots=True)
class CompressionEstimate:
    original_bytes: int
    estimated_bytes: int
    savings_percent: float
    compressed_pixels: np.ndarray
    warnings: list[str] = field(default_factory=list)


class CompressionService:
    """Computes genuine encoded size estimates and decoded preview pixels for comparison."""

    def __init__(
        self,
        codec_service: CodecService,
        conversion_service: ConversionService,
    ) -> None:
        self.codec_service = codec_service
        self.conversion_service = conversion_service

    def estimate_and_preview(
        self,
        doc: ImageDocument,
        target_format_id: str,
        options: EncodeOptions,
    ) -> CompressionEstimate:
        spec = self.conversion_service.registry.get_spec(target_format_id)
        ext = spec.extensions[0] if spec else f".{target_format_id}"
        warnings = self.conversion_service.analyze_warnings(doc, target_format_id, options)

        with tempfile.TemporaryDirectory() as tmp_dir:
            tmp_out = Path(tmp_dir) / f"preview{ext}"
            self.codec_service.encode_document(doc, tmp_out, target_format_id, options=options)
            estimated_size = tmp_out.stat().st_size
            decoded_preview = self.codec_service.decode_file(tmp_out)

        orig_size = doc.file_size_bytes or int(doc.primary_pixels.nbytes)
        savings = ((orig_size - estimated_size) / orig_size * 100.0) if orig_size > 0 else 0.0
        return CompressionEstimate(
            original_bytes=orig_size,
            estimated_bytes=estimated_size,
            savings_percent=savings,
            compressed_pixels=decoded_preview.primary_pixels,
            warnings=warnings,
        )

    def export_compressed(
        self,
        doc: ImageDocument,
        output_path: Path,
        target_format_id: str,
        options: EncodeOptions,
        *,
        allow_overwrite: bool = False,
    ) -> ConversionResult:
        req = ConversionRequest(
            source_path=doc.source_path,
            target_format_id=target_format_id,
            output_dir=output_path.parent,
            output_filename=output_path.stem,
            options=options,
            allow_overwrite=allow_overwrite,
            allow_animation_flatten=True,
        )
        return self.conversion_service.convert_document(doc, req)
