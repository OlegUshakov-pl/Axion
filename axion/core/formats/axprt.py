"""Native part format (``.axprt``)."""
from __future__ import annotations

from pathlib import Path

from axion.core.errors import FormatError
from axion.core.formats.common import load, save_part
from axion.core.part import PartDocument

save = save_part


def load_part(path: str | Path) -> PartDocument:
    """Open a ``.axprt`` file and require a part document."""
    document = load(path)
    if not isinstance(document, PartDocument):
        raise FormatError(f"{path} does not contain a part document.")
    return document
