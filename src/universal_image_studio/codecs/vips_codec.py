"""libvips / pyvips high-performance decoder/encoder backend."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from universal_image_studio.core.document import (
    ColorInfo,
    FrameData,
    ImageDocument,
    MetadataBundle,
)
from universal_image_studio.core.exceptions import DecodeError, EncodeError

from .base import BaseDecoder, BaseEncoder, DecodeOptions, EncodeOptions


class VipsCodec(BaseDecoder, BaseEncoder):
    """High-throughput libvips image decoder/encoder plugin."""

    name = "pyvips (libvips)"

    def __init__(self) -> None:
        import pyvips

        self._vips = pyvips
        self.version = f"{pyvips.__version__} / libvips {pyvips.version(0)}.{pyvips.version(1)}.{pyvips.version(2)}"

    def decode(self, path: Path, format_id: str, options: DecodeOptions | None = None) -> ImageDocument:
        try:
            vimg = self._vips.Image.new_from_file(str(path), access="sequential")
            vimg = vimg.autorot()
            if vimg.bands > 4:
                vimg = vimg.extract_band(0, n=4)
            if vimg.format not in ("uchar", "ushort", "float"):
                vimg = vimg.cast("uchar")

            arr = vimg.numpy()
            bit_depth = 8
            if arr.dtype == np.uint16:
                bit_depth = 16
            elif np.issubdtype(arr.dtype, np.floating):
                bit_depth = 32
            channels = 1 if arr.ndim == 2 else int(arr.shape[2])
            has_alpha = channels in (2, 4)

            icc_bytes = None
            try:
                if vimg.get_typeof("icc-profile-data") != 0:
                    icc_bytes = bytes(vimg.get("icc-profile-data"))
            except Exception:
                pass

            return ImageDocument(
                source_path=path,
                format_id=format_id,
                format_name=format_id.upper(),
                width=int(vimg.width),
                height=int(vimg.height),
                frames=[FrameData(pixels=arr, duration_ms=100)],
                color=ColorInfo(
                    color_space="Grayscale" if channels == 1 else "sRGB",
                    bit_depth=bit_depth,
                    channels=channels,
                    has_alpha=has_alpha,
                    icc_profile=icc_bytes,
                ),
                metadata=MetadataBundle(),
                file_size_bytes=path.stat().st_size,
                decoder_name=self.name,
            )
        except Exception as exc:
            raise DecodeError(f"libvips failed to decode {path.name}: {exc}") from exc

    def encode(
        self,
        document: ImageDocument,
        output_path: Path,
        target_format_id: str,
        options: EncodeOptions | None = None,
    ) -> None:
        opts = options or EncodeOptions()
        try:
            arr = np.asarray(document.primary_pixels)
            if not opts.preserve_alpha and arr.ndim == 3 and arr.shape[2] == 4:
                arr = arr[:, :, :3]
            vimg = self._vips.Image.new_from_array(np.ascontiguousarray(arr))
            ext_map = {
                "png": ".png",
                "jpeg": ".jpg",
                "webp": ".webp",
                "tiff": ".tif",
                "avif": ".avif",
                "heic": ".heic",
                "jxl": ".jxl",
                "jp2": ".jp2",
            }
            suffix = ext_map.get(target_format_id)
            if suffix is None:
                raise EncodeError(f"libvips cannot encode '{target_format_id}'")
            save_kwargs = {}
            if target_format_id in ("jpeg", "webp", "avif", "heic", "jxl"):
                save_kwargs["Q"] = int(max(1, min(100, opts.quality)))
            if target_format_id in ("webp", "avif", "heic", "jxl") and opts.lossless:
                save_kwargs["lossless"] = True
            vimg.write_to_file(str(output_path), **save_kwargs)
        except Exception as exc:
            raise EncodeError(f"libvips encode failed: {exc}") from exc
