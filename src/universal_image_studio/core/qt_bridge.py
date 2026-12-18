"""Qt QImage conversion helpers for rendering numpy image buffers."""

from __future__ import annotations

import numpy as np
from PySide6.QtGui import QImage


def numpy_to_qimage(pixels: np.ndarray) -> QImage:
    """Convert an HxW, HxWx3, or HxWx4 numpy array (uint8, uint16, or float32) to QImage."""
    arr = np.asarray(pixels)
    if arr.dtype == np.uint16:
        arr = (arr >> 8).astype(np.uint8)
    elif np.issubdtype(arr.dtype, np.floating):
        rgb = np.clip(arr, 0.0, None)
        if rgb.max() > 1.0:
            rgb = rgb / (1.0 + rgb)
        arr = np.clip(rgb * 255.0 + 0.5, 0, 255).astype(np.uint8)
    elif arr.dtype != np.uint8:
        arr = np.clip(arr, 0, 255).astype(np.uint8)

    if arr.ndim == 2:
        h, w = arr.shape
        arr = np.ascontiguousarray(arr)
        return QImage(arr.data, w, h, w, QImage.Format.Format_Grayscale8).copy()

    h, w, ch = arr.shape
    if ch == 1:
        arr = np.ascontiguousarray(arr[:, :, 0])
        return QImage(arr.data, w, h, w, QImage.Format.Format_Grayscale8).copy()
    if ch == 2:
        rgba = np.empty((h, w, 4), dtype=np.uint8)
        rgba[:, :, 0] = arr[:, :, 0]
        rgba[:, :, 1] = arr[:, :, 0]
        rgba[:, :, 2] = arr[:, :, 0]
        rgba[:, :, 3] = arr[:, :, 1]
        arr = np.ascontiguousarray(rgba)
        return QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    if ch == 3:
        arr = np.ascontiguousarray(arr)
        return QImage(arr.data, w, h, w * 3, QImage.Format.Format_RGB888).copy()
    if ch >= 4:
        arr = np.ascontiguousarray(arr[:, :, :4])
        return QImage(arr.data, w, h, w * 4, QImage.Format.Format_RGBA8888).copy()
    raise ValueError(f"Unsupported channel count: {ch}")
