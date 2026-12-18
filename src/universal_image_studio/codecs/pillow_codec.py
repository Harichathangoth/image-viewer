"""Pillow-based decoder and encoder plugin (PNG, JPEG, WebP, JP2/OpenJPEG, TIFF, GIF, BMP, ICO, TGA, PSD, PPM)."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import numpy as np
from PIL import ExifTags, Image, ImageOps, ImageSequence

from universal_image_studio.core.document import (
    ColorInfo,
    FrameData,
    ImageDocument,
    MetadataBundle,
)
from universal_image_studio.core.exceptions import DecodeError, EncodeError

from .base import BaseDecoder, BaseEncoder, DecodeOptions, EncodeOptions

_FORMAT_TO_PILLOW = {
    "png": "PNG",
    "jpeg": "JPEG",
    "webp": "WEBP",
    "jp2": "JPEG2000",
    "tiff": "TIFF",
    "gif": "GIF",
    "bmp": "BMP",
    "ico": "ICO",
    "tga": "TGA",
    "ppm": "PPM",
}


def extract_pillow_metadata(img: Image.Image) -> tuple[dict[str, Any], bytes | None, bytes | str | None, int]:
    """Extract human-readable EXIF dictionary, raw EXIF bytes, XMP, and orientation tag."""
    exif_dict: dict[str, Any] = {}
    orientation = 1
    raw_exif = img.info.get("exif")
    if not isinstance(raw_exif, bytes):
        raw_exif = None

    try:
        exif_obj = img.getexif()
        for tag_id, value in exif_obj.items():
            tag_name = ExifTags.TAGS.get(tag_id, f"Tag_{tag_id}")
            if tag_name == "Orientation" and isinstance(value, int):
                orientation = value
            if isinstance(value, bytes):
                exif_dict[str(tag_name)] = f"<{len(value)} bytes>"
            else:
                exif_dict[str(tag_name)] = value
    except Exception:
        pass

    xmp = img.info.get("xmp") or img.info.get("XML:com.adobe.xmp")
    if xmp is not None and not isinstance(xmp, (bytes, str)):
        xmp = str(xmp)
    return exif_dict, raw_exif, xmp, orientation


def extract_icc_description(icc_bytes: bytes | None) -> str | None:
    if not icc_bytes:
        return None
    try:
        from PIL import ImageCms

        profile = ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))
        desc = ImageCms.getProfileDescription(profile)
        return desc.strip() if desc else "Embedded ICC"
    except Exception:
        return f"Embedded ICC ({len(icc_bytes)} bytes)"


def _pillow_frame_to_numpy(frame: Image.Image) -> tuple[np.ndarray, bool, int, int]:
    """Convert a single Pillow image frame to numpy array plus (has_alpha, bit_depth, channels)."""
    mode = frame.mode
    if mode in ("I;16", "I;16L", "I;16B", "I;16N"):
        arr16 = np.asarray(frame, dtype=np.uint16)
        return arr16, False, 16, 1

    has_alpha = mode in ("RGBA", "LA", "PA", "RGBa") or (
        mode == "P" and "transparency" in frame.info
    )
    if mode in ("L",):
        arr = np.asarray(frame, dtype=np.uint8)
        return arr, False, 8, 1
    target = "RGBA" if has_alpha else "RGB"
    converted = frame.convert(target)
    arr = np.asarray(converted, dtype=np.uint8)
    return arr, has_alpha, 8, arr.shape[2]


class PillowCodec(BaseDecoder, BaseEncoder):
    """Unified Pillow decoder and encoder."""

    name = "Pillow"

    def decode(self, path: Path, format_id: str, options: DecodeOptions | None = None) -> ImageDocument:
        try:
            with Image.open(path) as img:
                exif_dict, raw_exif, xmp, orientation = extract_pillow_metadata(img)
                icc_bytes = img.info.get("icc_profile")
                if not isinstance(icc_bytes, bytes):
                    icc_bytes = None
                dpi = img.info.get("dpi")
                loop_count = int(img.info.get("loop", 0) or 0)
                n_frames = getattr(img, "n_frames", 1)

                frames: list[FrameData] = []
                has_alpha = False
                bit_depth = 8
                channels = 3

                if n_frames > 1:
                    for frame in ImageSequence.Iterator(img):
                        dur = int(frame.info.get("duration", img.info.get("duration", 100)) or 100)
                        dur = max(10, dur)
                        disposal = int(getattr(frame, "disposal_method", 0) or 0)
                        rgba_frame = frame.convert("RGBA")
                        arr = np.asarray(rgba_frame, dtype=np.uint8)
                        has_alpha = True
                        channels = 4
                        frames.append(FrameData(pixels=arr, duration_ms=dur, disposal=disposal))
                    if orientation != 1:
                        # Apply EXIF orientation consistently if animated frames exist
                        frames = [
                            FrameData(
                                pixels=np.asarray(
                                    ImageOps.exif_transpose(Image.fromarray(f.pixels))
                                ),
                                duration_ms=f.duration_ms,
                                disposal=f.disposal,
                            )
                            for f in frames
                        ]
                else:
                    transposed = ImageOps.exif_transpose(img)
                    arr, has_alpha, bit_depth, channels = _pillow_frame_to_numpy(transposed)
                    frames.append(FrameData(pixels=arr, duration_ms=100))

                h, w = frames[0].height, frames[0].width
                tags = {
                    k: str(v)
                    for k, v in img.info.items()
                    if k not in ("exif", "icc_profile", "xmp", "XML:com.adobe.xmp")
                }
                return ImageDocument(
                    source_path=path,
                    format_id=format_id,
                    format_name=(img.format or format_id).upper(),
                    width=w,
                    height=h,
                    frames=frames,
                    color=ColorInfo(
                        color_space="Grayscale" if channels == 1 else "sRGB",
                        bit_depth=bit_depth,
                        channels=channels,
                        has_alpha=has_alpha,
                        icc_profile=icc_bytes,
                        icc_description=extract_icc_description(icc_bytes),
                    ),
                    metadata=MetadataBundle(
                        exif=exif_dict,
                        xmp=xmp,
                        raw_exif_bytes=raw_exif,
                        tags=tags,
                        orientation=1 if orientation != 1 else orientation,
                        dpi=dpi if isinstance(dpi, tuple) else None,
                    ),
                    file_size_bytes=path.stat().st_size,
                    loop_count=loop_count,
                    decoder_name=self.name,
                )
        except Exception as exc:
            raise DecodeError(f"Pillow failed to decode {path.name}: {exc}") from exc

    def encode(
        self,
        document: ImageDocument,
        output_path: Path,
        target_format_id: str,
        options: EncodeOptions | None = None,
    ) -> None:
        opts = options or EncodeOptions()
        pil_format = _FORMAT_TO_PILLOW.get(target_format_id.lower())
        if pil_format is None:
            raise EncodeError(f"Pillow cannot encode format '{target_format_id}'")

        try:
            pil_frames = [
                _numpy_to_pil(frame.pixels, keep_alpha=opts.preserve_alpha)
                for frame in document.frames
            ]
            if not pil_frames:
                raise EncodeError("Document has no frames to encode")

            save_kwargs: dict[str, Any] = {}
            if opts.preserve_metadata and opts.preserve_icc and document.color.icc_profile:
                if target_format_id in ("png", "jpeg", "webp", "tiff", "jp2"):
                    save_kwargs["icc_profile"] = document.color.icc_profile
            if opts.preserve_metadata and opts.preserve_exif and document.metadata.raw_exif_bytes:
                if target_format_id in ("png", "jpeg", "webp", "tiff"):
                    save_kwargs["exif"] = document.metadata.raw_exif_bytes
            if opts.preserve_metadata and opts.preserve_xmp and document.metadata.xmp:
                if target_format_id in ("png", "webp", "tiff"):
                    xmp_bytes = (
                        document.metadata.xmp.encode("utf-8")
                        if isinstance(document.metadata.xmp, str)
                        else document.metadata.xmp
                    )
                    save_kwargs["xmp"] = xmp_bytes

            if target_format_id == "jpeg":
                pil_frames = [f.convert("RGB") for f in pil_frames]
                save_kwargs["quality"] = int(max(1, min(100, opts.quality)))
                save_kwargs["optimize"] = True
            elif target_format_id == "png":
                save_kwargs["compress_level"] = int(max(0, min(9, opts.effort)))
                save_kwargs["optimize"] = True
            elif target_format_id == "webp":
                save_kwargs["quality"] = int(max(1, min(100, opts.quality)))
                save_kwargs["lossless"] = bool(opts.lossless)
                save_kwargs["method"] = int(max(0, min(6, round(opts.effort * 6 / 9))))
            elif target_format_id == "tiff":
                save_kwargs["compression"] = "tiff_deflate" if opts.lossless else "tiff_lzw"
            elif target_format_id == "jp2":
                if opts.lossless:
                    save_kwargs["irreversible"] = False
                else:
                    save_kwargs["irreversible"] = True
                    # Pillow OpenJPEG uses quality_layers as compression ratio / dB
                    q_layer = max(1, int((101 - opts.quality) * 0.6))
                    save_kwargs["quality_layers"] = [q_layer]
            elif target_format_id == "bmp":
                if not opts.preserve_alpha:
                    pil_frames = [f.convert("RGB") for f in pil_frames]
            elif target_format_id == "ppm":
                pil_frames = [f.convert("RGB") for f in pil_frames]

            first = pil_frames[0]
            if len(pil_frames) > 1 and opts.preserve_animation and target_format_id in ("gif", "webp", "png"):
                durations = [max(10, f.duration_ms) for f in document.frames]
                save_kwargs["save_all"] = True
                save_kwargs["append_images"] = pil_frames[1:]
                save_kwargs["duration"] = durations
                save_kwargs["loop"] = document.loop_count
                if target_format_id == "gif":
                    save_kwargs["disposal"] = 2

            first.save(output_path, format=pil_format, **save_kwargs)
        except Exception as exc:
            raise EncodeError(f"Pillow failed to encode {target_format_id}: {exc}") from exc


def _numpy_to_pil(pixels: np.ndarray, *, keep_alpha: bool = True) -> Image.Image:
    arr = np.asarray(pixels)
    if arr.dtype == np.uint16:
        if arr.ndim == 2:
            return Image.fromarray(arr, mode="I;16")
        arr = (arr >> 8).astype(np.uint8)
    elif np.issubdtype(arr.dtype, np.floating):
        rgb = np.clip(arr, 0.0, None)
        if rgb.max() > 1.0:
            rgb = rgb / (1.0 + rgb)
        arr = np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
    elif arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)

    if arr.ndim == 2:
        return Image.fromarray(arr, mode="L")
    ch = arr.shape[2]
    if ch == 1:
        return Image.fromarray(arr[:, :, 0], mode="L")
    if ch == 2:
        if keep_alpha:
            return Image.fromarray(arr, mode="LA")
        return Image.fromarray(arr[:, :, 0], mode="L")
    if ch == 3:
        return Image.fromarray(arr, mode="RGB")
    if keep_alpha:
        return Image.fromarray(arr[:, :, :4], mode="RGBA")
    return Image.fromarray(arr[:, :, :3], mode="RGB")
