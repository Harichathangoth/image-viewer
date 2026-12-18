"""JPEG XL (pillow-jxl-plugin / libjxl) codec plugin."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageOps, ImageSequence

from universal_image_studio.core.document import (
    ColorInfo,
    FrameData,
    ImageDocument,
    MetadataBundle,
)
from universal_image_studio.core.exceptions import DecodeError, EncodeError

from .base import BaseDecoder, BaseEncoder, DecodeOptions, EncodeOptions
from .pillow_codec import _numpy_to_pil, extract_icc_description, extract_pillow_metadata


class JxlCodec(BaseDecoder, BaseEncoder):
    """JPEG XL decoder and encoder powered by pillow-jxl-plugin (libjxl)."""

    name = "pillow-jxl (libjxl)"

    def __init__(self) -> None:
        import pillow_jxl  # noqa: F401

        self.version = str(getattr(pillow_jxl, "__version__", "installed"))

    def decode(self, path: Path, format_id: str, options: DecodeOptions | None = None) -> ImageDocument:
        try:
            with Image.open(path) as img:
                exif_dict, raw_exif, xmp, orientation = extract_pillow_metadata(img)
                icc_bytes = img.info.get("icc_profile")
                if not isinstance(icc_bytes, bytes):
                    icc_bytes = None
                n_frames = getattr(img, "n_frames", 1)
                frames: list[FrameData] = []
                has_alpha = False
                if n_frames > 1:
                    for frame in ImageSequence.Iterator(img):
                        dur = max(10, int(frame.info.get("duration", 100) or 100))
                        rgba = frame.convert("RGBA")
                        frames.append(FrameData(pixels=np.asarray(rgba, dtype=np.uint8), duration_ms=dur))
                    has_alpha = True
                else:
                    transposed = ImageOps.exif_transpose(img)
                    has_alpha = transposed.mode in ("RGBA", "LA", "PA")
                    conv = transposed.convert("RGBA" if has_alpha else "RGB")
                    frames.append(FrameData(pixels=np.asarray(conv, dtype=np.uint8), duration_ms=100))

                h, w = frames[0].height, frames[0].width
                return ImageDocument(
                    source_path=path,
                    format_id="jxl",
                    format_name="JPEG XL",
                    width=w,
                    height=h,
                    frames=frames,
                    color=ColorInfo(
                        color_space="sRGB",
                        bit_depth=8,
                        channels=frames[0].channels,
                        has_alpha=has_alpha,
                        icc_profile=icc_bytes,
                        icc_description=extract_icc_description(icc_bytes),
                    ),
                    metadata=MetadataBundle(
                        exif=exif_dict,
                        xmp=xmp,
                        raw_exif_bytes=raw_exif,
                        orientation=1 if orientation != 1 else orientation,
                    ),
                    file_size_bytes=path.stat().st_size,
                    decoder_name=self.name,
                )
        except Exception as exc:
            raise DecodeError(f"JPEG XL decode failed for {path.name}: {exc}") from exc

    def encode(
        self,
        document: ImageDocument,
        output_path: Path,
        target_format_id: str,
        options: EncodeOptions | None = None,
    ) -> None:
        opts = options or EncodeOptions()
        try:
            pil_img = _numpy_to_pil(document.primary_pixels, keep_alpha=opts.preserve_alpha)
            if pil_img.mode == "L":
                pil_img = pil_img.convert("RGB")
            save_kwargs: dict[str, Any] = {
                "lossless": bool(opts.lossless),
                "quality": 100 if opts.lossless else int(max(1, min(100, opts.quality))),
                "effort": int(max(1, min(9, opts.effort or 7))),
            }
            if opts.preserve_metadata and opts.preserve_icc and document.color.icc_profile:
                save_kwargs["icc_profile"] = document.color.icc_profile
            if opts.preserve_metadata and opts.preserve_exif and document.metadata.raw_exif_bytes:
                save_kwargs["exif"] = document.metadata.raw_exif_bytes
            pil_img.save(output_path, format="JXL", **save_kwargs)
        except Exception as exc:
            raise EncodeError(f"JPEG XL encode failed: {exc}") from exc
