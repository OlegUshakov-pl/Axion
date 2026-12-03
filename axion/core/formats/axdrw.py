"""Native drawing format (``.axdrw``)."""
from __future__ import annotations

from pathlib import Path

from axion.core.drawing import DrawingDocument
from axion.core.errors import FormatError
from axion.core.formats.common import load, save_drawing

save = save_drawing


def load_drawing(path: str | Path) -> DrawingDocument:
    """Open an ``.axdrw`` file and require a drawing document."""
    document = load(path)
    if not isinstance(document, DrawingDocument):
        raise FormatError(f"{path} does not contain a drawing document.")
    return document
