"""High-performance libvips image processing helpers with clean fallback."""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np

logger = logging.getLogger(__name__)


def is_vips_available() -> bool:
    try:
        import pyvips  # noqa: F401

        return True
    except Exception:
        return False


def vips_resize(pixels: np.ndarray, width: int, height: int) -> np.ndarray | None:
    """Resize a numpy pixel buffer rapidly using libvips Lanczos3 kernel."""
    try:
        import pyvips

        arr = np.ascontiguousarray(pixels)
        vimg = pyvips.Image.new_from_array(arr)
        h_scale = width / max(1, vimg.width)
        v_scale = height / max(1, vimg.height)
        resized = vimg.resize(h_scale, vscale=v_scale, kernel="lanczos3")
        return np.asarray(resized.numpy(), dtype=arr.dtype)
    except Exception as exc:
        logger.debug("vips_resize fallback: %s", exc)
        return None


def vips_fast_thumbnail_bytes(path: Path, max_dim: int = 160) -> bytes | None:
    """Generate PNG thumbnail bytes directly via libvips shrink-on-load."""
    try:
        import pyvips

        thumb = pyvips.Image.thumbnail(str(path), max_dim, height=max_dim)
        return bytes(thumb.pngsave_buffer())
    except Exception:
        return None
