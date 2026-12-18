"""Signature-based image format detection (magic bytes first, extension only for disambiguation)."""

from __future__ import annotations

import gzip
import struct
from pathlib import Path

from .models import DetectionResult

_ISOBMFF_AVIF_BRANDS = {b"avif", b"avis"}
_ISOBMFF_HEIF_BRANDS = {b"heic", b"heix", b"hevc", b"hevx", b"mif1", b"msf1", b"heim", b"heis"}
_ISOBMFF_CR3_BRANDS = {b"crx "}
_RAW_TIFF_EXTS = {".dng", ".nef", ".arw", ".orf", ".rw2", ".pef", ".srw", ".cr2"}

_EXTENSION_MAP: dict[str, str] = {
    ".png": "png",
    ".apng": "png",
    ".jpg": "jpeg",
    ".jpeg": "jpeg",
    ".jpe": "jpeg",
    ".webp": "webp",
    ".avif": "avif",
    ".heic": "heic",
    ".heif": "heic",
    ".hif": "heic",
    ".jxl": "jxl",
    ".jp2": "jp2",
    ".j2k": "jp2",
    ".jpf": "jp2",
    ".jpx": "jp2",
    ".tif": "tiff",
    ".tiff": "tiff",
    ".gif": "gif",
    ".bmp": "bmp",
    ".dib": "bmp",
    ".ico": "ico",
    ".svg": "svg",
    ".svgz": "svg",
    ".exr": "exr",
    ".hdr": "hdr",
    ".tga": "tga",
    ".psd": "psd",
    ".cr2": "raw",
    ".cr3": "raw",
    ".nef": "raw",
    ".arw": "raw",
    ".dng": "raw",
    ".raf": "raw",
    ".orf": "raw",
    ".rw2": "raw",
    ".pef": "raw",
    ".srw": "raw",
    ".ppm": "ppm",
    ".pgm": "ppm",
    ".pbm": "ppm",
}


class FormatDetector:
    """Detects image file formats using file header signatures rather than file extensions alone."""

    @staticmethod
    def detect(path: Path) -> DetectionResult:
        path = Path(path)
        ext = path.suffix.lower()
        try:
            with path.open("rb") as fh:
                head = fh.read(4096)
                fh.seek(0, 2)
                size = fh.tell()
                tail = b""
                if size >= 26:
                    fh.seek(max(0, size - 26))
                    tail = fh.read(26)
        except OSError as exc:
            return DetectionResult(
                format_id="unknown",
                confidence="unknown",
                matched_by=f"io_error: {exc}",
            )

        detected_id, matched_by, detail = FormatDetector.detect_bytes(head, tail=tail, ext_hint=ext)
        expected_id = _EXTENSION_MAP.get(ext)
        mismatch = (
            detected_id != "unknown"
            and expected_id is not None
            and expected_id != detected_id
            and not (expected_id == "raw" and detected_id == "tiff")
        )
        if detected_id != "unknown":
            return DetectionResult(
                format_id=detected_id,
                confidence="signature" if "signature" in matched_by or "box" in matched_by else "header+extension",
                matched_by=matched_by,
                extension_mismatch=mismatch,
                detail=detail,
            )

        if expected_id is not None:
            return DetectionResult(
                format_id=expected_id,
                confidence="extension",
                matched_by=f"extension:{ext}",
                extension_mismatch=False,
            )

        return DetectionResult(
            format_id="unknown",
            confidence="unknown",
            matched_by="unrecognized",
        )

    @staticmethod
    def detect_bytes(
        head: bytes,
        *,
        tail: bytes = b"",
        ext_hint: str = "",
    ) -> tuple[str, str, str]:
        if len(head) < 4:
            return "unknown", "too_short", ""

        # PNG (and APNG)
        if head.startswith(b"\x89PNG\r\n\x1a\n"):
            is_apng = b"acTL" in head[:512]
            return "png", "signature:png", "apng" if is_apng else ""

        # JPEG
        if head.startswith(b"\xff\xd8\xff"):
            return "jpeg", "signature:jpeg", ""

        # GIF
        if head.startswith((b"GIF87a", b"GIF89a")):
            return "gif", "signature:gif", head[:6].decode("ascii", errors="ignore")

        # WebP (RIFF....WEBP)
        if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            return "webp", "signature:riff_webp", ""

        # BMP
        if head.startswith(b"BM"):
            return "bmp", "signature:bmp", ""

        # ICO
        if head.startswith(b"\x00\x00\x01\x00"):
            return "ico", "signature:ico", ""

        # OpenEXR
        if head.startswith(b"\x76\x2f\x31\x01"):
            return "exr", "signature:openexr", ""

        # Radiance HDR
        if head.startswith((b"#?RADIANCE", b"#?RGBE")):
            return "hdr", "signature:radiance_hdr", ""

        # JPEG XL codestream or ISOBMFF container
        if head.startswith(b"\xff\x0a") or head.startswith(b"\x00\x00\x00\x0cJXL \r\n\x87\n"):
            return "jxl", "signature:jxl", ""

        # JPEG 2000 container or codestream
        if head.startswith(b"\x00\x00\x00\x0cjP  \r\n\x87\n") or head.startswith(b"\xff\x4f\xff\x51"):
            return "jp2", "signature:jp2", ""

        # Fujifilm RAF
        if head.startswith(b"FUJIFILMCCD-RAW"):
            return "raw", "signature:raf", "RAF"

        # Photoshop PSD
        if head.startswith(b"8BPS"):
            return "psd", "signature:psd", ""

        # Netpbm
        if head[:2] in (b"P1", b"P2", b"P3", b"P4", b"P5", b"P6") and head[2:3] in (b" ", b"\n", b"\r", b"\t"):
            return "ppm", "signature:netpbm", ""

        # ISOBMFF (AVIF / HEIC / HEIF / CR3)
        if len(head) >= 16 and head[4:8] == b"ftyp":
            box_size = struct.unpack(">I", head[:4])[0]
            major = head[8:12]
            compatible: set[bytes] = {major}
            end = min(len(head), box_size if box_size >= 16 else len(head))
            for pos in range(16, end - 3, 4):
                compatible.add(head[pos : pos + 4])
            if compatible & _ISOBMFF_AVIF_BRANDS:
                return "avif", "box:ftyp_avif", major.decode("ascii", errors="ignore")
            if compatible & _ISOBMFF_CR3_BRANDS:
                return "raw", "box:ftyp_cr3", "CR3"
            if compatible & _ISOBMFF_HEIF_BRANDS:
                return "heic", "box:ftyp_heif", major.decode("ascii", errors="ignore")

        # TIFF and TIFF-derived RAW (CR2, NEF, ARW, DNG, ORF, RW2)
        if head.startswith((b"II*\x00", b"MM\x00*", b"II+\x00", b"MM\x00+")):
            # Canon CR2 carries "CR\x02\x00" at offset 8
            if len(head) >= 12 and head[8:10] == b"CR":
                return "raw", "signature:cr2", "CR2"
            # Olympus ORF uses IIRO / IIRS
            if ext_hint in _RAW_TIFF_EXTS or b"DNG" in head[:256]:
                return "raw", "header+extension:tiff_raw", ext_hint.lstrip(".").upper()
            return "tiff", "signature:tiff", ""
        if head.startswith((b"IIRO", b"IIRS")):
            return "raw", "signature:orf", "ORF"

        # Gzipped SVG (SVGZ)
        if head.startswith(b"\x1f\x8b") and ext_hint == ".svgz":
            try:
                decompressed = gzip.decompress(head[:4096])
                if b"<svg" in decompressed.lower():
                    return "svg", "signature:svgz", "svgz"
            except Exception:
                # Stream might be truncated in 4096-byte preview
                return "svg", "header+extension:gzip_svgz", "svgz"

        # Plaintext XML/SVG
        stripped = head.lstrip(b"\xef\xbb\xbf \t\r\n").lower()
        if stripped.startswith(b"<svg") or (stripped.startswith(b"<?xml") and b"<svg" in stripped):
            return "svg", "signature:svg_xml", ""

        # TGA footer signature ("TRUEVISION-XFILE.\x00")
        if tail.endswith(b"TRUEVISION-XFILE.\x00") or (ext_hint == ".tga" and len(head) >= 18):
            return "tga", "signature:tga" if tail.endswith(b"TRUEVISION-XFILE.\x00") else "header+extension:tga", ""

        return "unknown", "no_signature_match", ""
