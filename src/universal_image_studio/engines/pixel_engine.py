"""Non-destructive pixel-processing engine for resize, crop, rotate, flip, and color adjustments."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageEnhance

from universal_image_studio.core.document import FrameData, ImageDocument
from universal_image_studio.engines.vips_engine import vips_resize


@dataclass(slots=True)
class EditOperations:
    """Declarative non-destructive edit pipeline."""

    target_width: int | None = None
    target_height: int | None = None
    crop_x: int = 0
    crop_y: int = 0
    crop_w: int = 0
    crop_h: int = 0
    rotate_degrees: int = 0  # 0, 90, 180, 270
    flip_horizontal: bool = False
    flip_vertical: bool = False
    brightness: int = 0  # -100 .. +100
    contrast: int = 0  # -100 .. +100
    saturation: int = 0  # -100 .. +100

    @property
    def is_identity(self) -> bool:
        return (
            self.target_width is None
            and self.target_height is None
            and self.crop_w <= 0
            and self.crop_h <= 0
            and (self.rotate_degrees % 360) == 0
            and not self.flip_horizontal
            and not self.flip_vertical
            and self.brightness == 0
            and self.contrast == 0
            and self.saturation == 0
        )


class PixelEngine:
    """Applies EditOperations cleanly while preserving alpha, metadata, and multi-frame animation."""

    @staticmethod
    def apply(doc: ImageDocument, ops: EditOperations) -> ImageDocument:
        if ops.is_identity:
            return doc

        new_frames: list[FrameData] = []
        for frame in doc.frames:
            transformed = PixelEngine._transform_frame(frame.pixels, ops)
            new_frames.append(
                FrameData(
                    pixels=transformed,
                    duration_ms=frame.duration_ms,
                    disposal=frame.disposal,
                    blend=frame.blend,
                )
            )
        return doc.clone_with_pixels(new_frames[0].pixels, frames=new_frames)

    @staticmethod
    def _transform_frame(pixels: np.ndarray, ops: EditOperations) -> np.ndarray:
        arr = np.asarray(pixels)
        orig_dtype = arr.dtype

        # 1. Crop (clamped safely to image bounds)
        if ops.crop_w > 0 and ops.crop_h > 0:
            h, w = arr.shape[0], arr.shape[1]
            x0 = max(0, min(w - 1, ops.crop_x))
            y0 = max(0, min(h - 1, ops.crop_y))
            x1 = max(x0 + 1, min(w, x0 + ops.crop_w))
            y1 = max(y0 + 1, min(h, y0 + ops.crop_h))
            arr = arr[y0:y1, x0:x1]

        # 2. Rotate (exact 90-degree increments)
        rot = (ops.rotate_degrees % 360) // 90
        if rot:
            # np.rot90 rotates counter-clockwise; negative k rotates clockwise
            arr = np.rot90(arr, k=-rot)

        # 3. Flip
        if ops.flip_horizontal:
            arr = np.fliplr(arr)
        if ops.flip_vertical:
            arr = np.flipud(arr)

        # 4. Resize
        cur_h, cur_w = arr.shape[0], arr.shape[1]
        tw = ops.target_width if ops.target_width and ops.target_width > 0 else cur_w
        th = ops.target_height if ops.target_height and ops.target_height > 0 else cur_h
        if (tw, th) != (cur_w, cur_h):
            resized = vips_resize(arr, tw, th)
            if resized is not None:
                arr = resized
            else:
                arr = PixelEngine._pillow_resize(arr, tw, th)

        # 5. Brightness, Contrast, Saturation adjustments (preserving alpha)
        if ops.brightness != 0 or ops.contrast != 0 or ops.saturation != 0:
            arr = PixelEngine._adjust_bcs(arr, ops.brightness, ops.contrast, ops.saturation, orig_dtype)

        return np.ascontiguousarray(arr)

    @staticmethod
    def _pillow_resize(arr: np.ndarray, width: int, height: int) -> np.ndarray:
        if np.issubdtype(arr.dtype, np.floating) or arr.dtype == np.uint16:
            # Channel-wise resize for high-bit-depth buffers
            channels = [arr] if arr.ndim == 2 else [arr[:, :, c] for c in range(arr.shape[2])]
            out_ch = []
            for ch in channels:
                pil_ch = Image.fromarray(ch.astype(np.float32), mode="F").resize(
                    (width, height), Image.Resampling.LANCZOS
                )
                out_ch.append(np.asarray(pil_ch, dtype=arr.dtype))
            return out_ch[0] if arr.ndim == 2 else np.stack(out_ch, axis=2)

        pil = Image.fromarray(arr)
        resized = pil.resize((width, height), Image.Resampling.LANCZOS)
        return np.asarray(resized, dtype=arr.dtype)

    @staticmethod
    def _adjust_bcs(
        arr: np.ndarray,
        brightness: int,
        contrast: int,
        saturation: int,
        orig_dtype: np.dtype,
    ) -> np.ndarray:
        b_factor = max(0.05, 1.0 + brightness / 100.0)
        c_factor = max(0.05, 1.0 + contrast / 100.0)
        s_factor = max(0.0, 1.0 + saturation / 100.0)

        if np.issubdtype(orig_dtype, np.floating) or orig_dtype == np.uint16:
            scale = 65535.0 if orig_dtype == np.uint16 else 1.0
            f = arr.astype(np.float32) / scale
            alpha = None
            if f.ndim == 3 and f.shape[2] in (2, 4):
                alpha = f[:, :, -1:]
                rgb = f[:, :, :-1]
            else:
                rgb = f

            rgb = rgb * b_factor
            mean = rgb.mean(axis=(0, 1), keepdims=True)
            rgb = (rgb - mean) * c_factor + mean
            if rgb.ndim == 3 and rgb.shape[2] >= 3 and s_factor != 1.0:
                luma = (
                    0.2126 * rgb[:, :, 0:1]
                    + 0.7152 * rgb[:, :, 1:2]
                    + 0.0722 * rgb[:, :, 2:3]
                )
                rgb = luma + (rgb - luma) * s_factor
            if orig_dtype == np.uint16:
                rgb = np.clip(rgb * 65535.0, 0, 65535).astype(np.uint16)
                return np.concatenate([rgb, (alpha * 65535.0).astype(np.uint16)], axis=2) if alpha is not None else rgb
            rgb = np.clip(rgb, 0.0, None).astype(np.float32)
            return np.concatenate([rgb, alpha], axis=2) if alpha is not None else rgb

        # Standard 8-bit path via PIL ImageEnhance (alpha preserved intact)
        alpha_ch = None
        if arr.ndim == 3 and arr.shape[2] == 4:
            alpha_ch = arr[:, :, 3:4]
            pil_rgb = Image.fromarray(arr[:, :, :3], mode="RGB")
        elif arr.ndim == 3 and arr.shape[2] == 3:
            pil_rgb = Image.fromarray(arr, mode="RGB")
        else:
            pil_rgb = Image.fromarray(arr.squeeze(), mode="L")

        if brightness != 0:
            pil_rgb = ImageEnhance.Brightness(pil_rgb).enhance(b_factor)
        if contrast != 0:
            pil_rgb = ImageEnhance.Contrast(pil_rgb).enhance(c_factor)
        if saturation != 0 and pil_rgb.mode == "RGB":
            pil_rgb = ImageEnhance.Color(pil_rgb).enhance(s_factor)

        out = np.asarray(pil_rgb, dtype=np.uint8)
        if alpha_ch is not None:
            return np.concatenate([out, alpha_ch], axis=2)
        return out
