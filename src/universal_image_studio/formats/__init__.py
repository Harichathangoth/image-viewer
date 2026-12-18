"""Format detection and central capability registry."""

from .detector import FormatDetector
from .models import BackendCapability, DetectionResult, FormatDiagnostics, FormatSpec
from .registry import BUILTIN_FORMATS, FormatRegistry

__all__ = [
    "BUILTIN_FORMATS",
    "BackendCapability",
    "DetectionResult",
    "FormatDetector",
    "FormatDiagnostics",
    "FormatRegistry",
    "FormatSpec",
]
