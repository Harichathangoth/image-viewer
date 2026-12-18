"""Domain-specific exceptions for Universal Image Studio."""


class StudioError(Exception):
    """Base exception for application errors."""


class FormatDetectionError(StudioError):
    """Raised when an input file's format cannot be recognized."""


class UnsupportedFormatError(StudioError):
    """Raised when no verified decoder or encoder exists for a format."""


class DecodeError(StudioError):
    """Raised when decoding an image file fails or the file is corrupted."""


class EncodeError(StudioError):
    """Raised when encoding or validating an output image fails."""


class OutputValidationError(EncodeError):
    """Raised when a newly exported image fails post-write verification."""


class OverwriteProtectedError(StudioError):
    """Raised when an operation would overwrite an existing file without consent."""


class CancelledError(StudioError):
    """Raised when an asynchronous task is cancelled by the user."""
