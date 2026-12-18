"""SVG / SVGZ vector rasterizer plugin powered by resvg-py."""

from __future__ import annotations

import gzip
import io
from pathlib import Path

import numpy as np
from PIL import Image

from universal_image_studio.core.document import (
    ColorInfo,
    FrameData,
    ImageDocument,
    MetadataBundle,
)
from universal_image_studio.core.exceptions import DecodeError

from .base import BaseDecoder, DecodeOptions


class SvgCodec(BaseDecoder):
    """Rasterizes SVG and SVGZ files cleanly using resvg."""

    name = "resvg"

    def __init__(self) -> None:
        import resvg_py

        self._resvg = resvg_py
        self.version = str(getattr(resvg_py, "__version__", "resvg-py"))

    def decode(self, path: Path, format_id: str, options: DecodeOptions | None = None) -> ImageDocument:
        opts = options or DecodeOptions()
        try:
            raw_bytes = path.read_bytes()
            if raw_bytes.startswith(b"\x1f\x8b") or path.suffix.lower() == ".svgz":
                raw_bytes = gzip.decompress(raw_bytes)
            svg_str = raw_bytes.decode("utf-8", errors="replace")

            kwargs: dict[str, object] = {"svg_string": svg_str}
            if opts.svg_width is not None:
                kwargs["width"] = int(opts.svg_width)
            if opts.svg_height is not None:
                kwargs["height"] = int(opts.svg_height)
            if opts.svg_scale and opts.svg_scale != 1.0 and opts.svg_width is None and opts.svg_height is None:
                kwargs["zoom"] = float(opts.svg_scale)

            png_bytes = self._resvg.svg_to_bytes(**kwargs)
            with Image.open(io.BytesIO(png_bytes)) as img:
                rgba = img.convert("RGBA")
                arr = np.asarray(rgba, dtype=np.uint8)
                return ImageDocument(
                    source_path=path,
                    format_id="svg",
                    format_name="SVG (Vector)",
                    width=rgba.width,
                    height=rgba.height,
                    frames=[FrameData(pixels=arr, duration_ms=100)],
                    color=ColorInfo(
                        color_space="sRGB",
                        bit_depth=8,
                        channels=4,
                        has_alpha=True,
                    ),
                    metadata=MetadataBundle(tags={"vector_source": "SVG"}),
                    file_size_bytes=path.stat().st_size,
                    decoder_name=self.name,
                )
        except Exception as exc:
            raise DecodeError(f"resvg failed to rasterize {path.name}: {exc}") from exc
