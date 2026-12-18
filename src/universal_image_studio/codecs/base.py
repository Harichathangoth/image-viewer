"""Codec plugin interfaces and shared decode/encode option dataclasses."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path

from universal_image_studio.core.document import ImageDocument


@dataclass(slots=True)
class DecodeOptions:
    """Options passed to decoder plugins."""

    high_bit_depth: bool = True
    svg_scale: float = 1.0
    svg_width: int | None = None
    svg_height: int | None = None
    raw_use_camera_wb: bool = True
    raw_output_bps: int = 8  # 8 or 16


@dataclass(slots=True)
class EncodeOptions:
    """Options passed to encoder plugins."""

    quality: int = 90
    lossless: bool = False
    effort: int = 6
    preserve_metadata: bool = True
    preserve_exif: bool = True
    preserve_xmp: bool = True
    preserve_icc: bool = True
    preserve_alpha: bool = True
    preserve_animation: bool = True


class BaseDecoder(ABC):
    """Abstract decoder plugin interface."""

    name: str = "base"

    @abstractmethod
    def decode(self, path: Path, format_id: str, options: DecodeOptions | None = None) -> ImageDocument:
        """Decode the file at `path` into an ImageDocument."""


class BaseEncoder(ABC):
    """Abstract encoder plugin interface."""

    name: str = "base"

    @abstractmethod
    def encode(
        self,
        document: ImageDocument,
        output_path: Path,
        target_format_id: str,
        options: EncodeOptions | None = None,
    ) -> None:
        """Encode `document` to `output_path` in `target_format_id`."""
