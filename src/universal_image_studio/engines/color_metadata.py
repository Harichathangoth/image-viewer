"""EXIF, XMP, and ICC color profile inspection and policy filtering."""

from __future__ import annotations

import io
from dataclasses import dataclass

from PIL import ImageCms

from universal_image_studio.core.document import ColorInfo, ImageDocument, MetadataBundle


@dataclass(slots=True)
class MetadataPolicy:
    preserve_exif: bool = True
    preserve_xmp: bool = True
    preserve_icc: bool = True


class ColorMetadataEngine:
    """Inspects and filters EXIF, XMP, and ICC metadata cleanly."""

    @staticmethod
    def describe_icc(icc_bytes: bytes | None) -> str:
        if not icc_bytes:
            return ""
        lines: list[str] = [f"Profile Size: {len(icc_bytes):,} bytes"]
        try:
            profile = ImageCms.ImageCmsProfile(io.BytesIO(icc_bytes))
            desc = ImageCms.getProfileDescription(profile)
            name = ImageCms.getProfileName(profile)
            info = ImageCms.getProfileInfo(profile)
            cspace = getattr(profile.profile, "xcolor_space", None)
            if desc:
                lines.append(f"Description: {desc.strip()}")
            if name and name.strip() != (desc or "").strip():
                lines.append(f"Name: {name.strip()}")
            if cspace:
                lines.append(f"Color Space: {cspace}")
            if info:
                lines.append("")
                lines.append(info.strip())
        except Exception as exc:
            lines.append(f"Unable to parse detailed ICC tags: {exc}")
        return "\n".join(lines)

    @staticmethod
    def build_inspection_report(doc: ImageDocument) -> tuple[dict[str, list[tuple[str, str]]], str, str]:
        sections: dict[str, list[tuple[str, str]]] = {
            "Image Properties": [
                ("Format", f"{doc.format_name} ({doc.format_id.upper()})"),
                ("Dimensions", f"{doc.width} × {doc.height} px"),
                ("Bit Depth", f"{doc.color.bit_depth}-bit"),
                ("Color Space", doc.color.color_space),
                ("Channels", str(doc.color.channels)),
                ("Transparency", "Yes (Alpha)" if doc.color.has_alpha else "No"),
                ("HDR", "Yes" if doc.color.is_hdr else "No"),
                ("Animation", f"{doc.frame_count} frames (loop={doc.loop_count})" if doc.is_animated else "Static (1 frame)"),
                ("File Size", f"{doc.file_size_bytes:,} bytes"),
                ("Decoder", doc.decoder_name or "Unknown"),
            ]
        }
        if doc.metadata.dpi:
            sections["Image Properties"].append(("DPI", f"{doc.metadata.dpi[0]} × {doc.metadata.dpi[1]}"))

        if doc.metadata.exif:
            sections["EXIF Tags"] = [(str(k), str(v)) for k, v in sorted(doc.metadata.exif.items())]
        else:
            sections["EXIF Tags"] = [("Status", "No EXIF tags embedded")]

        if doc.metadata.tags:
            sections["Codec / Container Tags"] = [
                (str(k), str(v)) for k, v in sorted(doc.metadata.tags.items())
            ]

        xmp_raw = doc.metadata.xmp
        if isinstance(xmp_raw, bytes):
            xmp_text = xmp_raw.decode("utf-8", errors="replace")
        else:
            xmp_text = xmp_raw or ""

        icc_text = ColorMetadataEngine.describe_icc(doc.color.icc_profile)
        return sections, xmp_text, icc_text

    @staticmethod
    def apply_policy(doc: ImageDocument, policy: MetadataPolicy) -> ImageDocument:
        """Return a derived ImageDocument with EXIF, XMP, or ICC stripped according to policy."""
        new_color = ColorInfo(
            color_space=doc.color.color_space,
            bit_depth=doc.color.bit_depth,
            channels=doc.color.channels,
            has_alpha=doc.color.has_alpha,
            icc_profile=doc.color.icc_profile if policy.preserve_icc else None,
            icc_description=doc.color.icc_description if policy.preserve_icc else None,
            is_hdr=doc.color.is_hdr,
        )
        new_meta = MetadataBundle(
            exif=dict(doc.metadata.exif) if policy.preserve_exif else {},
            xmp=doc.metadata.xmp if policy.preserve_xmp else None,
            raw_exif_bytes=doc.metadata.raw_exif_bytes if policy.preserve_exif else None,
            tags=dict(doc.metadata.tags) if (policy.preserve_exif or policy.preserve_xmp) else {},
            orientation=doc.metadata.orientation,
            dpi=doc.metadata.dpi,
        )
        return doc.clone_with_pixels(doc.primary_pixels, frames=doc.frames, color=new_color, metadata=new_meta)
