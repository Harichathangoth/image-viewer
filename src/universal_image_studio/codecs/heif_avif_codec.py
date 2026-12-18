"""HEIC/HEIF (pillow-heif / libheif) and AVIF (pillow-avif-plugin / libavif) codec plugins."""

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


class HeifCodec(BaseDecoder, BaseEncoder):
    """HEIC/HEIF decoder and encoder powered by pillow-heif (libheif)."""

    name = "pillow-heif (libheif)"

    def __init__(self) -> None:
        import pillow_heif

        pillow_heif.register_heif_opener()
        self.version = f"{pillow_heif.__version__} / libheif {pillow_heif.libheif_version()}"

    def decode(self, path: Path, format_id: str, options: DecodeOptions | None = None) -> ImageDocument:
        try:
            with Image.open(path) as img:
                exif_dict, raw_exif, xmp, orientation = extract_pillow_metadata(img)
                icc_bytes = img.info.get("icc_profile")
                if not isinstance(icc_bytes, bytes):
                    icc_bytes = None
                transposed = ImageOps.exif_transpose(img)
                has_alpha = transposed.mode in ("RGBA", "LA", "PA")
                converted = transposed.convert("RGBA" if has_alpha else "RGB")
                arr = np.asarray(converted, dtype=np.uint8)
                return ImageDocument(
                    source_path=path,
                    format_id="heic",
                    format_name="HEIC / HEIF",
                    width=converted.width,
                    height=converted.height,
                    frames=[FrameData(pixels=arr, duration_ms=100)],
                    color=ColorInfo(
                        color_space="sRGB",
                        bit_depth=8,
                        channels=arr.shape[2],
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
            raise DecodeError(f"HEIF decode failed for {path.name}: {exc}") from exc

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
                "quality": -1 if opts.lossless else int(max(1, min(100, opts.quality))),
            }
            if opts.preserve_metadata and opts.preserve_icc and document.color.icc_profile:
                save_kwargs["icc_profile"] = document.color.icc_profile
            if opts.preserve_metadata and opts.preserve_exif and document.metadata.raw_exif_bytes:
                save_kwargs["exif"] = document.metadata.raw_exif_bytes
            if opts.preserve_metadata and opts.preserve_xmp and document.metadata.xmp:
                save_kwargs["xmp"] = (
                    document.metadata.xmp.encode("utf-8")
                    if isinstance(document.metadata.xmp, str)
                    else document.metadata.xmp
                )
            pil_img.save(output_path, format="HEIF", **save_kwargs)
        except Exception as exc:
            raise EncodeError(f"HEIF encode failed: {exc}") from exc


class AvifCodec(BaseDecoder, BaseEncoder):
    """AVIF decoder and encoder powered by pillow-avif-plugin (libavif)."""

    name = "pillow-avif (libavif)"

    def __init__(self) -> None:
        import pillow_avif  # noqa: F401

        self.version = str(getattr(pillow_avif, "__version__", "installed"))

    def decode(self, path: Path, format_id: str, options: DecodeOptions | None = None) -> ImageDocument:
        try:
            with Image.open(path) as img:
                exif_dict, raw_exif, xmp, orientation = extract_pillow_metadata(img)
                icc_bytes = img.info.get("icc_profile")
                if not isinstance(icc_bytes, bytes):
                    icc_bytes = None
                loop_count = int(img.info.get("loop", 0) or 0)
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
                    format_id="avif",
                    format_name="AVIF",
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
                    loop_count=loop_count,
                    decoder_name=self.name,
                )
        except Exception as exc:
            raise DecodeError(f"AVIF decode failed for {path.name}: {exc}") from exc

    def encode(
        self,
        document: ImageDocument,
        output_path: Path,
        target_format_id: str,
        options: EncodeOptions | None = None,
    ) -> None:
        opts = options or EncodeOptions()
        try:
            pil_frames = [_numpy_to_pil(f.pixels, keep_alpha=opts.preserve_alpha) for f in document.frames]
            pil_frames = [f.convert("RGBA" if f.mode in ("RGBA", "LA", "PA") else "RGB") for f in pil_frames]
            save_kwargs: dict[str, Any] = {
                "quality": 100 if opts.lossless else int(max(1, min(100, opts.quality))),
                "speed": int(max(0, min(10, 10 - opts.effort))),
            }
            if opts.preserve_metadata and opts.preserve_icc and document.color.icc_profile:
                save_kwargs["icc_profile"] = document.color.icc_profile
            if opts.preserve_metadata and opts.preserve_exif and document.metadata.raw_exif_bytes:
                save_kwargs["exif"] = document.metadata.raw_exif_bytes
            if opts.preserve_metadata and opts.preserve_xmp and document.metadata.xmp:
                save_kwargs["xmp"] = (
                    document.metadata.xmp.encode("utf-8")
                    if isinstance(document.metadata.xmp, str)
                    else document.metadata.xmp
                )
            if len(pil_frames) > 1 and opts.preserve_animation:
                save_kwargs["save_all"] = True
                save_kwargs["append_images"] = pil_frames[1:]
                save_kwargs["duration"] = [max(10, f.duration_ms) for f in document.frames]
                save_kwargs["loop"] = document.loop_count

            pil_frames[0].save(output_path, format="AVIF", **save_kwargs)
        except Exception as exc:
            raise EncodeError(f"AVIF encode failed: {exc}") from exc
