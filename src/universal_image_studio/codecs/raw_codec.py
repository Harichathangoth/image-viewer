"""Camera RAW decoder plugin powered by rawpy / LibRaw."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from universal_image_studio.core.document import (
    ColorInfo,
    FrameData,
    ImageDocument,
    MetadataBundle,
)
from universal_image_studio.core.exceptions import DecodeError

from .base import BaseDecoder, DecodeOptions


class RawCodec(BaseDecoder):
    """Decodes camera RAW formats (CR2, CR3, NEF, ARW, DNG, RAF, ORF, RW2) via LibRaw."""

    name = "rawpy (LibRaw)"

    def __init__(self) -> None:
        import rawpy

        self._rawpy = rawpy
        ver = getattr(rawpy, "libraw_version", None)
        if isinstance(ver, tuple):
            self.version = f"{rawpy.__version__} / LibRaw {'.'.join(map(str, ver))}"
        else:
            self.version = str(rawpy.__version__)

    def decode(self, path: Path, format_id: str, options: DecodeOptions | None = None) -> ImageDocument:
        opts = options or DecodeOptions()
        bps = 16 if opts.high_bit_depth and opts.raw_output_bps == 16 else 8
        try:
            with self._rawpy.imread(str(path)) as raw:
                rgb = raw.postprocess(
                    use_camera_wb=opts.raw_use_camera_wb,
                    output_bps=bps,
                    no_auto_bright=False,
                )
                arr = np.ascontiguousarray(rgb)
                tags = {
                    "raw_type": str(getattr(raw, "raw_type", "")),
                    "num_colors": str(getattr(raw, "num_colors", "")),
                    "color_desc": str(getattr(raw, "color_desc", "")),
                }
                h, w = int(arr.shape[0]), int(arr.shape[1])
                return ImageDocument(
                    source_path=path,
                    format_id="raw",
                    format_name=f"RAW ({path.suffix.lstrip('.').upper()})",
                    width=w,
                    height=h,
                    frames=[FrameData(pixels=arr, duration_ms=100)],
                    color=ColorInfo(
                        color_space="sRGB",
                        bit_depth=bps,
                        channels=arr.shape[2],
                        has_alpha=False,
                    ),
                    metadata=MetadataBundle(tags=tags),
                    file_size_bytes=path.stat().st_size,
                    decoder_name=self.name,
                )
        except Exception as exc:
            raise DecodeError(f"LibRaw failed to decode {path.name}: {exc}") from exc
