"""Viewer service: image loading, folder listing, navigation, and cached fast thumbnails."""

from __future__ import annotations

import hashlib
import logging
import threading
from collections import OrderedDict
from pathlib import Path
from typing import Callable

import numpy as np
from PIL import Image, ImageOps
from PySide6.QtCore import Qt
from PySide6.QtGui import QImage

from universal_image_studio.core.document import (
    ColorInfo,
    FrameData,
    ImageDocument,
    MetadataBundle,
)
from universal_image_studio.core.exceptions import DecodeError
from universal_image_studio.core.paths import get_cache_dir
from universal_image_studio.core.qt_bridge import numpy_to_qimage
from universal_image_studio.engines.vips_engine import vips_fast_thumbnail_bytes

logger = logging.getLogger(__name__)

BASELINE_IMAGE_EXTENSIONS = {
    ".png",
    ".jpg",
    ".jpeg",
    ".webp",
    ".gif",
    ".bmp",
    ".tif",
    ".tiff",
    ".ico",
    ".avif",
    ".heic",
    ".heif",
    ".jxl",
    ".jp2",
    ".j2k",
    ".svg",
    ".svgz",
    ".exr",
    ".hdr",
    ".tga",
    ".dng",
    ".cr2",
    ".cr3",
    ".nef",
    ".arw",
    ".raf",
    ".orf",
    ".rw2",
}


class ViewerService:
    """Handles image opening, folder scanning, prev/next navigation, and cached thumbnail generation."""

    def __init__(
        self,
        decode_fn: Callable[[Path], ImageDocument] | None = None,
        supported_extensions_fn: Callable[[], set[str]] | None = None,
        max_memory_cache: int = 256,
    ) -> None:
        self._decode_fn = decode_fn
        self._supported_extensions_fn = supported_extensions_fn
        self._max_memory_cache = max_memory_cache
        self._thumb_cache: OrderedDict[str, bytes] = OrderedDict()
        self._cache_lock = threading.Lock()

    def set_decoder(
        self,
        decode_fn: Callable[[Path], ImageDocument],
        supported_extensions_fn: Callable[[], set[str]] | None = None,
    ) -> None:
        self._decode_fn = decode_fn
        self._supported_extensions_fn = supported_extensions_fn

    def load_image(self, path: Path) -> ImageDocument:
        path = Path(path)
        if not path.is_file():
            raise DecodeError(f"File does not exist: {path}")
        if self._decode_fn is not None:
            return self._decode_fn(path)
        return self._baseline_pillow_decode(path)

    def list_folder_images(self, folder: Path, search_query: str = "") -> list[Path]:
        folder = Path(folder)
        if not folder.is_dir():
            return []
        exts = (
            self._supported_extensions_fn()
            if self._supported_extensions_fn is not None
            else BASELINE_IMAGE_EXTENSIONS
        )
        query = search_query.strip().lower()
        files = [
            p
            for p in folder.iterdir()
            if p.is_file()
            and p.suffix.lower() in exts
            and (not query or query in p.name.lower())
        ]
        files.sort(key=lambda p: p.name.lower())
        return files

    def _thumb_cache_key(self, path: Path, max_size: tuple[int, int]) -> str:
        st = path.stat()
        raw = f"{path.resolve()}|{st.st_mtime_ns}|{st.st_size}|{max_size[0]}x{max_size[1]}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]

    def generate_thumbnail_qimage(self, path: Path, max_size: tuple[int, int] = (128, 104)) -> QImage:
        """Generate a cached thumbnail using libvips shrink-on-load when available."""
        path = Path(path)
        if not path.is_file():
            return QImage()

        try:
            key = self._thumb_cache_key(path, max_size)
        except OSError:
            return QImage()

        # 1. Check in-memory LRU cache
        with self._cache_lock:
            cached_bytes = self._thumb_cache.get(key)
            if cached_bytes is not None:
                self._thumb_cache.move_to_end(key)
                qimg = QImage.fromData(cached_bytes, "PNG")
                if not qimg.isNull():
                    return qimg

        # 2. Check disk cache
        thumb_dir = get_cache_dir() / "thumbs"
        thumb_dir.mkdir(parents=True, exist_ok=True)
        disk_path = thumb_dir / f"{key}.png"
        if disk_path.is_file():
            try:
                data = disk_path.read_bytes()
                qimg = QImage.fromData(data, "PNG")
                if not qimg.isNull():
                    self._store_mem_cache(key, data)
                    return qimg
            except OSError:
                pass

        # 3. Fast libvips shrink-on-load for supported raster formats
        ext = path.suffix.lower()
        if ext in {".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff", ".avif", ".heic", ".jxl", ".jp2"}:
            png_bytes = vips_fast_thumbnail_bytes(path, max_dim=max(max_size))
            if png_bytes:
                qimg = QImage.fromData(png_bytes, "PNG")
                if not qimg.isNull():
                    self._persist_thumb(key, disk_path, png_bytes)
                    return qimg

        # 4. Fallback to full decoder + Qt smooth scale
        try:
            doc = self.load_image(path)
            qimg = numpy_to_qimage(doc.primary_pixels).scaled(
                max_size[0],
                max_size[1],
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
            if not qimg.isNull():
                from PySide6.QtCore import QBuffer, QIODevice

                buf = QBuffer()
                buf.open(QIODevice.OpenModeFlag.WriteOnly)
                qimg.save(buf, "PNG")
                self._persist_thumb(key, disk_path, bytes(buf.data()))
            return qimg
        except Exception as exc:
            logger.debug("Thumbnail failed for %s: %s", path, exc)
            return QImage()

    def _store_mem_cache(self, key: str, data: bytes) -> None:
        with self._cache_lock:
            self._thumb_cache[key] = data
            self._thumb_cache.move_to_end(key)
            while len(self._thumb_cache) > self._max_memory_cache:
                self._thumb_cache.popitem(last=False)

    def _persist_thumb(self, key: str, disk_path: Path, data: bytes) -> None:
        self._store_mem_cache(key, data)
        try:
            disk_path.write_bytes(data)
        except OSError:
            pass

    @staticmethod
    def _baseline_pillow_decode(path: Path) -> ImageDocument:
        try:
            with Image.open(path) as img:
                img = ImageOps.exif_transpose(img)
                fmt = (img.format or path.suffix.lstrip(".") or "UNKNOWN").upper()
                has_alpha = img.mode in ("RGBA", "LA", "PA") or (
                    img.mode == "P" and "transparency" in img.info
                )
                target_mode = "RGBA" if has_alpha else "RGB"
                converted = img.convert(target_mode)
                arr = np.asarray(converted, dtype=np.uint8)
                icc = img.info.get("icc_profile")
                return ImageDocument(
                    source_path=path,
                    format_id=fmt.lower(),
                    format_name=fmt,
                    width=converted.width,
                    height=converted.height,
                    frames=[FrameData(pixels=arr, duration_ms=100)],
                    color=ColorInfo(
                        color_space="sRGB",
                        bit_depth=8,
                        channels=arr.shape[2],
                        has_alpha=has_alpha,
                        icc_profile=icc if isinstance(icc, bytes) else None,
                    ),
                    metadata=MetadataBundle(dpi=img.info.get("dpi")),
                    file_size_bytes=path.stat().st_size,
                    decoder_name="Pillow (baseline)",
                )
        except Exception as exc:
            raise DecodeError(f"Failed to decode {path.name}: {exc}") from exc
