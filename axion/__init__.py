"""Axion — a local-first 2D and 3D CAD editor.

The :mod:`axion.core` package is the headless document model. It has no
dependency on the web frontend or the local server, so it can be imported
and tested on its own.

Public document classes and helpers are exported from :mod:`axion.core` once
they are implemented; see ``docs/ARCHITECTURE.md`` and ``AXION_MIGRATION.md``.
"""
from __future__ import annotations

import re
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    tomllib = None  # type: ignore[assignment]

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
_PYPROJECT = _PROJECT_ROOT / "pyproject.toml"


def _read_version() -> str:
    """Read the application version from ``pyproject.toml`` (single source)."""
    try:
        text = _PYPROJECT.read_text(encoding="utf-8")
    except OSError:
        return "0.0.0"
    if tomllib is not None:
        try:
            return str(tomllib.loads(text)["project"]["version"])
        except (KeyError, ValueError, TypeError):
            pass
    match = re.search(r'(?m)^version\s*=\s*["\']([^"\']+)["\']', text)
    return match.group(1) if match else "0.0.0"


__version__ = _read_version()
