"""Runtime codec probing and registration into FormatRegistry."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from universal_image_studio.formats import BackendCapability, FormatRegistry

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class CodecRuntimeEnvironment:
    registry: FormatRegistry
    ffmpeg_codec: object | None = None
    vips_codec: object | None = None


def bootstrap_registry() -> CodecRuntimeEnvironment:
    """Probe installed image codecs at runtime and register verified decoders/encoders."""
    registry = FormatRegistry()
    env = CodecRuntimeEnvironment(registry=registry)

    # 1. Pillow core formats + OpenJPEG (JPEG 2000) + WebP
    try:
        import PIL
        from PIL import Image, features

        from .pillow_codec import PillowCodec

        pillow_codec = PillowCodec()
        pil_ver = PIL.__version__
        dec_formats = ["png", "jpeg", "tiff", "gif", "bmp", "ico", "tga", "ppm", "psd"]
        enc_formats = ["png", "jpeg", "tiff", "gif", "bmp", "ico", "tga", "ppm"]

        if features.check("webp"):
            dec_formats.append("webp")
            enc_formats.append("webp")
        if features.check("jpg_2000"):
            dec_formats.append("jp2")
            enc_formats.append("jp2")

        for fid in dec_formats:
            registry.register_decoder(
                BackendCapability(fid, "Pillow", pil_ver, priority=10),
                pillow_codec,
            )
        for fid in enc_formats:
            registry.register_encoder(
                BackendCapability(fid, "Pillow", pil_ver, priority=10),
                pillow_codec,
            )
    except Exception as exc:
        logger.warning("Pillow codec probe failed: %s", exc)

    # 2. HEIC / HEIF (pillow-heif / libheif)
    try:
        from PIL import Image

        from .heif_avif_codec import HeifCodec

        heif_codec = HeifCodec()
        if ".heic" in Image.registered_extensions():
            registry.register_decoder(
                BackendCapability("heic", heif_codec.name, heif_codec.version, priority=10),
                heif_codec,
            )
            registry.register_encoder(
                BackendCapability("heic", heif_codec.name, heif_codec.version, priority=10),
                heif_codec,
            )
    except Exception as exc:
        logger.info("HEIF codec unavailable: %s", exc)

    # 3. AVIF (pillow-avif-plugin / libavif)
    try:
        from PIL import Image

        from .heif_avif_codec import AvifCodec

        avif_codec = AvifCodec()
        if ".avif" in Image.registered_extensions():
            registry.register_decoder(
                BackendCapability("avif", avif_codec.name, avif_codec.version, priority=10),
                avif_codec,
            )
            registry.register_encoder(
                BackendCapability("avif", avif_codec.name, avif_codec.version, priority=10),
                avif_codec,
            )
    except Exception as exc:
        logger.info("AVIF codec unavailable: %s", exc)

    # 4. JPEG XL (pillow-jxl-plugin / libjxl)
    try:
        from PIL import Image

        from .jxl_codec import JxlCodec

        jxl_codec = JxlCodec()
        if ".jxl" in Image.registered_extensions():
            registry.register_decoder(
                BackendCapability("jxl", jxl_codec.name, jxl_codec.version, priority=10),
                jxl_codec,
            )
            registry.register_encoder(
                BackendCapability("jxl", jxl_codec.name, jxl_codec.version, priority=10),
                jxl_codec,
            )
    except Exception as exc:
        logger.info("JPEG XL codec unavailable: %s", exc)

    # 5. Camera RAW (rawpy / LibRaw) — Decode-only
    try:
        from .raw_codec import RawCodec

        raw_codec = RawCodec()
        registry.register_decoder(
            BackendCapability("raw", raw_codec.name, raw_codec.version, priority=10),
            raw_codec,
        )
    except Exception as exc:
        logger.info("Camera RAW codec unavailable: %s", exc)

    # 6. OpenEXR & Radiance HDR & High-Bit-Depth OIIO
    try:
        from .exr_oiio_codec import ExrOiioCodec

        exr_codec = ExrOiioCodec()
        for fid in ("exr", "hdr"):
            registry.register_decoder(
                BackendCapability(fid, exr_codec.name, exr_codec.version, priority=10),
                exr_codec,
            )
            registry.register_encoder(
                BackendCapability(fid, exr_codec.name, exr_codec.version, priority=10),
                exr_codec,
            )
        # High-bit-depth TIFF/TGA fallback
        for fid in ("tiff", "tga", "psd"):
            registry.register_decoder(
                BackendCapability(fid, exr_codec.name, exr_codec.version, priority=40),
                exr_codec,
            )
    except Exception as exc:
        logger.info("OpenEXR/OIIO codec unavailable: %s", exc)

    # 7. SVG / SVGZ (resvg-py) — Decode/rasterize only
    try:
        from .svg_codec import SvgCodec

        svg_codec = SvgCodec()
        registry.register_decoder(
            BackendCapability("svg", svg_codec.name, svg_codec.version, priority=10),
            svg_codec,
        )
    except Exception as exc:
        logger.info("SVG resvg codec unavailable: %s", exc)

    # 8. libvips (pyvips) — High-performance fallback decoder/encoder
    try:
        from .vips_codec import VipsCodec

        vips_codec = VipsCodec()
        env.vips_codec = vips_codec
        for fid in ("png", "jpeg", "webp", "tiff", "avif", "heic", "jxl", "jp2"):
            registry.register_decoder(
                BackendCapability(fid, vips_codec.name, vips_codec.version, priority=30),
                vips_codec,
            )
            registry.register_encoder(
                BackendCapability(fid, vips_codec.name, vips_codec.version, priority=30),
                vips_codec,
            )
    except Exception as exc:
        logger.info("libvips codec unavailable: %s", exc)

    # 9. FFmpeg bridge
    try:
        from .ffmpeg_codec import FfmpegCodec

        env.ffmpeg_codec = FfmpegCodec()
    except Exception as exc:
        logger.info("FFmpeg bridge unavailable: %s", exc)

    return env
