"""Errors raised when a price source cannot be used."""


class SourceError(RuntimeError):
    """A source failed, or its payload was not safe to store."""
