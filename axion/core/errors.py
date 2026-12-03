"""Exceptions raised by the headless Axion core."""
from __future__ import annotations


class AxionError(Exception):
    """Base class for every error raised by :mod:`axion.core`."""


class ValidationError(AxionError):
    """A document or one of its fields is structurally invalid."""


class FormatError(AxionError):
    """A file is not a readable Axion document."""


class UnsupportedSchemaError(FormatError):
    """A document uses a schema version newer than this build supports."""


class KernelError(AxionError):
    """The optional geometry kernel could not complete an operation."""


class KernelUnavailable(KernelError):
    """The optional OpenCascade kernel is not installed in this environment."""
