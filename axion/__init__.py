"""Axion — a local-first 2D and 3D CAD editor.

The :mod:`axion.core` package is the headless document model. It has no
dependency on the web frontend or the local server, so it can be imported
and tested on its own.

Public document classes and helpers are exported from :mod:`axion.core` once
they are implemented; see ``docs/ARCHITECTURE.md`` and ``AXION_MIGRATION.md``.
"""
from __future__ import annotations

__version__ = "0.1.0"
