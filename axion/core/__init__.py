"""Headless core: documents, geometry, sketches and native file formats.

This package must stay independent of ``axion.server`` and ``web/``.

Public API (implemented in Phase 1 of the migration)::

    from axion.core import (
        PartDocument,
        AssemblyDocument,
        DrawingDocument,
        load,
        save,
        migrate_kcad,
    )
"""
from __future__ import annotations
