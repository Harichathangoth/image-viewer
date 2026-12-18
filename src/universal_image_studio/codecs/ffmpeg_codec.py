"""FFmpeg-backed animation probe and frame extraction/encoding bridge."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

from universal_image_studio.core.exceptions import DecodeError, EncodeError


class FfmpegCodec:
    """Wraps imageio-ffmpeg / system ffmpeg for animated sequence inspection and export."""

    name = "FFmpeg"

    def __init__(self) -> None:
        import imageio_ffmpeg

        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if not exe or not Path(exe).exists():
            raise RuntimeError("FFmpeg binary not available")
        self.ffmpeg_exe = exe
        self.version = self._probe_version()

    def _probe_version(self) -> str:
        try:
            res = subprocess.run(
                [self.ffmpeg_exe, "-version"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            first_line = (res.stdout or "").splitlines()[0] if res.stdout else "FFmpeg"
            return first_line.strip()
        except Exception:
            return "FFmpeg"

    def extract_frames_to_dir(self, source_path: Path, target_dir: Path) -> list[Path]:
        """Extract all frames from an animated file into PNG files inside `target_dir`."""
        target_dir.mkdir(parents=True, exist_ok=True)
        pattern = target_dir / "frame_%05d.png"
        cmd = [
            self.ffmpeg_exe,
            "-y",
            "-i",
            str(source_path),
            str(pattern),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=60, check=False)
        if res.returncode != 0:
            raise DecodeError(f"FFmpeg frame extraction failed: {res.stderr.strip()}")
        frames = sorted(target_dir.glob("frame_*.png"))
        if not frames:
            raise DecodeError(f"FFmpeg extracted zero frames from {source_path.name}")
        return frames

    def encode_frames_to_animation(
        self,
        frame_paths: list[Path],
        output_path: Path,
        *,
        fps: float = 10.0,
        loop_count: int = 0,
    ) -> None:
        """Assemble sequential PNG frames into animated GIF or WebP using FFmpeg."""
        if not frame_paths:
            raise EncodeError("No frames provided for animation encoding")
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)
            for idx, src in enumerate(frame_paths):
                shutil.copy2(src, tmp_dir / f"f_{idx:05d}.png")
            pattern = tmp_dir / "f_%05d.png"
            cmd = [
                self.ffmpeg_exe,
                "-y",
                "-framerate",
                f"{max(1.0, fps):.2f}",
                "-i",
                str(pattern),
                "-loop",
                str(max(0, loop_count)),
                str(output_path),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=120, check=False)
            if res.returncode != 0 or not output_path.exists():
                raise EncodeError(f"FFmpeg animation encode failed: {res.stderr.strip()}")
