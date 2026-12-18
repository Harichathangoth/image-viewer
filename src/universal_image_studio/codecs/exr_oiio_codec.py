"""OpenEXR and OpenImageIO decoder/encoder plugin for EXR, HDR, and high-bit-depth workflows."""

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


class ExrOiioCodec(BaseDecoder, BaseEncoder):
    """Handles OpenEXR, Radiance HDR, and high-bit-depth formats via OpenImageIO + OpenEXR."""

    name = "OpenImageIO / OpenEXR"

    def __init__(self) -> None:
        import OpenEXR  # noqa: F401
        import OpenImageIO as oiio

        self._oiio = oiio
        self.version = f"OIIO {oiio.VERSION_STRING} / OpenEXR {OpenEXR.__version__}"

    def decode(self, path: Path, format_id: str, options: DecodeOptions | None = None) -> ImageDocument:
        oiio = self._oiio
        inp = None
        try:
            inp = oiio.ImageInput.open(str(path))
            if inp is None:
                raise DecodeError(oiio.geterror() or f"OpenImageIO could not open {path.name}")
            spec = inp.spec()
            is_hdr = format_id in ("exr", "hdr") or spec.format in (oiio.FLOAT, oiio.HALF)
            if is_hdr:
                pixels = inp.read_image("float")
                bit_depth = 32
                color_space = "Linear"
            elif spec.format == oiio.UINT16:
                pixels = inp.read_image("uint16")
                bit_depth = 16
                color_space = "sRGB"
            else:
                pixels = inp.read_image("uint8")
                bit_depth = 8
                color_space = "sRGB"

            if pixels is None:
                raise DecodeError(inp.geterror() or f"Failed reading pixel buffer for {path.name}")

            arr = np.ascontiguousarray(pixels)
            if arr.ndim == 2:
                channels = 1
            else:
                channels = int(arr.shape[2])
                if channels > 4:
                    arr = arr[:, :, :4]
                    channels = 4
            has_alpha = channels in (2, 4)
            tags = {}
            for attr in spec.extra_attribs:
                tags[str(attr.name)] = str(attr.value)

            return ImageDocument(
                source_path=path,
                format_id=format_id,
                format_name=format_id.upper(),
                width=int(spec.width),
                height=int(spec.height),
                frames=[FrameData(pixels=arr, duration_ms=100)],
                color=ColorInfo(
                    color_space=color_space,
                    bit_depth=bit_depth,
                    channels=channels,
                    has_alpha=has_alpha,
                    is_hdr=is_hdr,
                ),
                metadata=MetadataBundle(tags=tags),
                file_size_bytes=path.stat().st_size,
                decoder_name=self.name,
            )
        except DecodeError:
            raise
        except Exception as exc:
            raise DecodeError(f"OpenImageIO failed to decode {path.name}: {exc}") from exc
        finally:
            if inp is not None:
                inp.close()

    def encode(
        self,
        document: ImageDocument,
        output_path: Path,
        target_format_id: str,
        options: EncodeOptions | None = None,
    ) -> None:
        opts = options or EncodeOptions()
        oiio = self._oiio
        out = None
        try:
            arr = np.asarray(document.primary_pixels)
            if arr.ndim == 2:
                arr = arr[:, :, None]
            h, w, ch = arr.shape
            if target_format_id == "hdr" and ch >= 3:
                arr = arr[:, :, :3]
                ch = 3
            if not opts.preserve_alpha and ch == 4:
                arr = arr[:, :, :3]
                ch = 3

            if target_format_id in ("exr", "hdr"):
                if np.issubdtype(arr.dtype, np.integer):
                    max_val = float(np.iinfo(arr.dtype).max)
                    arr = (arr.astype(np.float32) / max_val)
                else:
                    arr = arr.astype(np.float32)
                pixel_type = oiio.FLOAT
            elif arr.dtype == np.uint16:
                pixel_type = oiio.UINT16
            else:
                arr = np.clip(arr, 0, 255).astype(np.uint8)
                pixel_type = oiio.UINT8

            out = oiio.ImageOutput.create(str(output_path))
            if out is None:
                raise EncodeError(oiio.geterror() or f"OpenImageIO cannot create writer for {output_path}")
            spec = oiio.ImageSpec(w, h, ch, pixel_type)
            if target_format_id == "exr":
                spec.attribute("compression", "zip" if opts.lossless else "dwaa")
            if not out.open(str(output_path), spec):
                raise EncodeError(out.geterror() or f"Failed to open {output_path} for writing")
            if not out.write_image(np.ascontiguousarray(arr)):
                raise EncodeError(out.geterror() or f"Failed writing pixel data to {output_path}")
        except EncodeError:
            raise
        except Exception as exc:
            raise EncodeError(f"OpenImageIO failed to encode {target_format_id}: {exc}") from exc
        finally:
            if out is not None:
                out.close()
