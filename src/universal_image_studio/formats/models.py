"""Format specification and capability models."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class FormatSpec:
    """Canonical specification of an image format."""

    format_id: str
    display_name: str
    extensions: tuple[str, ...]
    mime_types: tuple[str, ...]
    supports_alpha: bool = False
    supports_animation: bool = False
    supports_lossless: bool = True
    supports_lossy: bool = False
    supports_icc: bool = False
    supports_exif: bool = False
    supports_xmp: bool = False
    supports_high_bit_depth: bool = False
    is_vector: bool = False
    is_raw: bool = False


@dataclass(frozen=True, slots=True)
class DetectionResult:
    """Output of magic-byte signature detection."""

    format_id: str
    confidence: str  # "signature", "header+extension", "extension", "unknown"
    matched_by: str
    extension_mismatch: bool = False
    detail: str = ""


@dataclass(frozen=True, slots=True)
class BackendCapability:
    """Represents a verified decoder or encoder plugin registration."""

    format_id: str
    backend_name: str
    backend_version: str
    priority: int = 100
    notes: str = ""


@dataclass(frozen=True, slots=True)
class FormatDiagnostics:
    """Combined read/write status for a format in UI diagnostics."""

    spec: FormatSpec
    decoders: tuple[BackendCapability, ...] = field(default_factory=tuple)
    encoders: tuple[BackendCapability, ...] = field(default_factory=tuple)

    @property
    def can_decode(self) -> bool:
        return len(self.decoders) > 0

    @property
    def can_encode(self) -> bool:
        return len(self.encoders) > 0
