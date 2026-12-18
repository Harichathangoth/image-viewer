"""Core domain models, paths, logging, and exceptions."""

from .document import ColorInfo, FrameData, ImageDocument, MetadataBundle
from .exceptions import (
    CancelledError,
    DecodeError,
    EncodeError,
    FormatDetectionError,
    OutputValidationError,
    OverwriteProtectedError,
    StudioError,
    UnsupportedFormatError,
)
from .logging_config import setup_logging
from .paths import get_app_data_dir, get_cache_dir, get_database_path, get_logs_dir

__all__ = [
    "CancelledError",
    "ColorInfo",
    "DecodeError",
    "EncodeError",
    "FormatDetectionError",
    "FrameData",
    "ImageDocument",
    "MetadataBundle",
    "OutputValidationError",
    "OverwriteProtectedError",
    "StudioError",
    "UnsupportedFormatError",
    "get_app_data_dir",
    "get_cache_dir",
    "get_database_path",
    "get_logs_dir",
    "setup_logging",
]
