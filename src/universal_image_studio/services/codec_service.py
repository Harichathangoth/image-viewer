"""Unified codec dispatch using signature-based FormatDetector and FormatRegistry."""

from __future__ import annotations

import logging
from pathlib import Path

from universal_image_studio.codecs.base import DecodeOptions, EncodeOptions
from universal_image_studio.core.document import ImageDocument
from universal_image_studio.core.exceptions import DecodeError, EncodeError, UnsupportedFormatError
from universal_image_studio.formats import FormatDetector, FormatRegistry

logger = logging.getLogger(__name__)


class CodecService:
    """Routes decode and encode requests through signature detection and verified registry plugins."""

    def __init__(self, registry: FormatRegistry) -> None:
        self.registry = registry

    def decode_file(self, path: Path, options: DecodeOptions | None = None) -> ImageDocument:
        path = Path(path)
        if not path.is_file():
            raise DecodeError(f"File does not exist: {path}")

        detection = FormatDetector.detect(path)
        format_id = detection.format_id
        if format_id == "unknown":
            raise UnsupportedFormatError(f"Unrecognized image format: {path.name}")

        decoders = self.registry.get_decoders(format_id)
        if not decoders:
            raise UnsupportedFormatError(f"No verified decoder installed for '{format_id}'")

        errors: list[str] = []
        for cap, decoder in decoders:
            try:
                doc = decoder.decode(path, format_id, options=options)
                if detection.extension_mismatch:
                    doc.warnings.append(
                        f"File extension '{path.suffix}' does not match detected signature '{format_id.upper()}' ({detection.matched_by})."
                    )
                return doc
            except Exception as exc:
                logger.debug("Decoder %s failed on %s: %s", cap.backend_name, path.name, exc)
                errors.append(f"{cap.backend_name}: {exc}")

        raise DecodeError(f"All decoders failed for {path.name}: {'; '.join(errors)}")

    def encode_document(
        self,
        document: ImageDocument,
        output_path: Path,
        target_format_id: str,
        options: EncodeOptions | None = None,
    ) -> str:
        fid = target_format_id.lower()
        encoders = self.registry.get_encoders(fid)
        if not encoders:
            raise UnsupportedFormatError(f"No verified encoder installed for '{fid}'")

        errors: list[str] = []
        for cap, encoder in encoders:
            try:
                encoder.encode(document, output_path, fid, options=options)
                return cap.backend_name
            except Exception as exc:
                logger.debug("Encoder %s failed for %s: %s", cap.backend_name, fid, exc)
                errors.append(f"{cap.backend_name}: {exc}")

        raise EncodeError(f"All encoders failed for '{fid}': {'; '.join(errors)}")
