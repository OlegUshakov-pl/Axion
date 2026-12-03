"""Headless core: documents, geometry, sketches and native file formats.

This package has no dependency on ``axion.server`` or ``web/`` and can be
imported and tested with plain ``pytest``::

    from axion.core import (
        PartDocument,
        AssemblyDocument,
        DrawingDocument,
        load,
        save,
        migrate_kcad,
    )

    part = PartDocument(name="Bracket", units="mm")
    save(part, "bracket.axprt")
    document = load("bracket.axprt")
"""
from __future__ import annotations

from axion.core.assembly import AssemblyDocument
from axion.core.document import Document, SUPPORTED_SCHEMA_VERSION
from axion.core.drawing import DrawingDocument
from axion.core.errors import (
    AxionError,
    FormatError,
    KernelError,
    KernelUnavailable,
    UnsupportedSchemaError,
    ValidationError,
)
from axion.core.formats import load, save
from axion.core.formats.kcad import migrate_kcad
from axion.core.part import PartDocument

__all__ = [
    "AssemblyDocument",
    "AxionError",
    "Document",
    "DrawingDocument",
    "FormatError",
    "KernelError",
    "KernelUnavailable",
    "PartDocument",
    "SUPPORTED_SCHEMA_VERSION",
    "UnsupportedSchemaError",
    "ValidationError",
    "load",
    "migrate_kcad",
    "save",
]
