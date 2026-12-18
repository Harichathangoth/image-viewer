"""Unified image document model preserving pixel buffers, color, alpha, animation, and metadata."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np


@dataclass(slots=True)
class ColorInfo:
    """Color space, bit depth, alpha, and ICC profile metadata."""

    color_space: str = "sRGB"
    bit_depth: int = 8
    channels: int = 3
    has_alpha: bool = False
    icc_profile: bytes | None = None
    icc_description: str | None = None
    is_hdr: bool = False

    @property
    def summary(self) -> str:
        alpha_label = "+A" if self.has_alpha else ""
        hdr_label = " HDR" if self.is_hdr else ""
        return f"{self.color_space} {self.bit_depth}-bit ({self.channels}ch{alpha_label}){hdr_label}"


@dataclass(slots=True)
class MetadataBundle:
    """Structured image metadata container for EXIF, XMP, and codec tags."""

    exif: dict[str, Any] = field(default_factory=dict)
    xmp: bytes | str | None = None
    raw_exif_bytes: bytes | None = None
    tags: dict[str, Any] = field(default_factory=dict)
    orientation: int = 1
    dpi: tuple[float, float] | None = None

    @property
    def has_exif(self) -> bool:
        return bool(self.exif or self.raw_exif_bytes)

    @property
    def has_xmp(self) -> bool:
        return bool(self.xmp)


@dataclass(slots=True)
class FrameData:
    """Single raster frame inside an ImageDocument."""

    pixels: np.ndarray
    duration_ms: int = 100
    disposal: int = 0
    blend: int = 0

    @property
    def width(self) -> int:
        return int(self.pixels.shape[1])

    @property
    def height(self) -> int:
        return int(self.pixels.shape[0])

    @property
    def channels(self) -> int:
        return 1 if self.pixels.ndim == 2 else int(self.pixels.shape[2])


@dataclass(slots=True)
class ImageDocument:
    """Unified in-memory representation of a decoded image or animation."""

    source_path: Path | None
    format_id: str
    format_name: str
    width: int
    height: int
    frames: list[FrameData]
    color: ColorInfo = field(default_factory=ColorInfo)
    metadata: MetadataBundle = field(default_factory=MetadataBundle)
    file_size_bytes: int = 0
    loop_count: int = 0
    decoder_name: str = ""
    warnings: list[str] = field(default_factory=list)

    @property
    def frame_count(self) -> int:
        return len(self.frames)

    @property
    def is_animated(self) -> bool:
        return len(self.frames) > 1

    @property
    def primary_pixels(self) -> np.ndarray:
        if not self.frames:
            raise ValueError("ImageDocument contains no frames")
        return self.frames[0].pixels

    @property
    def resolution_text(self) -> str:
        return f"{self.width} × {self.height}"

    @property
    def aspect_ratio(self) -> float:
        return self.width / self.height if self.height > 0 else 0.0

    def clone_with_pixels(
        self,
        pixels: np.ndarray,
        *,
        frames: list[FrameData] | None = None,
        color: ColorInfo | None = None,
        metadata: MetadataBundle | None = None,
    ) -> ImageDocument:
        """Create a derived ImageDocument preserving source metadata unless overridden."""
        new_frames = frames if frames is not None else [FrameData(pixels=pixels)]
        h, w = new_frames[0].height, new_frames[0].width
        new_color = color or ColorInfo(
            color_space=self.color.color_space,
            bit_depth=self.color.bit_depth,
            channels=new_frames[0].channels,
            has_alpha=new_frames[0].channels in (2, 4),
            icc_profile=self.color.icc_profile,
            icc_description=self.color.icc_description,
            is_hdr=self.color.is_hdr,
        )
        return ImageDocument(
            source_path=self.source_path,
            format_id=self.format_id,
            format_name=self.format_name,
            width=w,
            height=h,
            frames=new_frames,
            color=new_color,
            metadata=metadata or self.metadata,
            file_size_bytes=self.file_size_bytes,
            loop_count=self.loop_count,
            decoder_name=self.decoder_name,
            warnings=list(self.warnings),
        )
