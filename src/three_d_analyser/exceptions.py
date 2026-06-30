"""Project-specific exceptions."""


class ThreeDAnalyserError(Exception):
    """Base exception for expected analyser failures."""


class UnsupportedFormatError(ThreeDAnalyserError):
    """Raised when the input file format is not supported."""


class DependencyUnavailableError(ThreeDAnalyserError):
    """Raised when an optional CAD dependency is required but unavailable."""


class ModelLoadError(ThreeDAnalyserError):
    """Raised when a model file cannot be loaded."""

