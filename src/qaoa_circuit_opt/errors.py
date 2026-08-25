"""Project-specific exceptions."""


class QcoError(Exception):
    """Base exception for expected project errors."""


class MissingBenchmarkDataError(QcoError):
    """Production characterization is absent or incomplete."""


class InvalidModelError(QcoError, ValueError):
    """A domain model violates an invariant."""
