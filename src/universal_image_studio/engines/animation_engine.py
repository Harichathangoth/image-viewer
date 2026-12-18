"""Multi-frame animation playback helper, frame extraction, and FFmpeg animation bridge."""

from __future__ import annotations

import tempfile
from pathlib import Path
from typing import Any

from PIL import Image

from universal_image_studio.core.document import ImageDocument
from universal_image_studio.core.exceptions import EncodeError


class AnimationEngine:
    """Manages frame timings, loop tracking, PNG frame extraction, and FFmpeg fallback export."""

    @staticmethod
    def total_duration_ms(doc: ImageDocument) -> int:
        return sum(max(10, f.duration_ms) for f in doc.frames)

    @staticmethod
    def average_fps(doc: ImageDocument) -> float:
        if not doc.frames:
            return 10.0
        total_ms = max(10, AnimationEngine.total_duration_ms(doc))
        return max(1.0, (len(doc.frames) * 1000.0) / total_ms)

    @staticmethod
    def extract_frames(
        doc: ImageDocument,
        output_dir: Path,
        prefix: str = "frame",
        *,
        ffmpeg_codec: Any | None = None,
    ) -> list[Path]:
        """Export every frame of an animated (or single-frame) document as lossless PNGs."""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        if doc.frames:
            extracted: list[Path] = []
            for idx, frame in enumerate(doc.frames, start=1):
                out_file = output_dir / f"{prefix}_{idx:04d}.png"
                pil = Image.fromarray(frame.pixels)
                save_kwargs = {}
                if doc.color.icc_profile:
                    save_kwargs["icc_profile"] = doc.color.icc_profile
                pil.save(out_file, format="PNG", **save_kwargs)
                extracted.append(out_file)
            return extracted

        if ffmpeg_codec is not None and doc.source_path is not None:
            return ffmpeg_codec.extract_frames_to_dir(doc.source_path, output_dir)

        raise EncodeError("Document contains no frames to extract")

    @staticmethod
    def export_animation_via_ffmpeg(
        doc: ImageDocument,
        output_path: Path,
        ffmpeg_codec: Any,
    ) -> None:
        """Assemble ImageDocument frames into an animated container using FFmpeg."""
        if ffmpeg_codec is None:
            raise EncodeError("FFmpeg backend is not available")
        with tempfile.TemporaryDirectory() as tmp:
            frame_paths = AnimationEngine.extract_frames(doc, Path(tmp), prefix="seq")
            fps = AnimationEngine.average_fps(doc)
            ffmpeg_codec.encode_frames_to_animation(
                frame_paths,
                Path(output_path),
                fps=fps,
                loop_count=doc.loop_count,
            )
