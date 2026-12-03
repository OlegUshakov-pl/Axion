"""Native assembly format (``.axasm``)."""
from __future__ import annotations

from pathlib import Path

from axion.core.assembly import AssemblyDocument
from axion.core.errors import FormatError
from axion.core.formats.common import load, save_assembly

save = save_assembly


def load_assembly(path: str | Path) -> AssemblyDocument:
    """Open an ``.axasm`` file and require an assembly document."""
    document = load(path)
    if not isinstance(document, AssemblyDocument):
        raise FormatError(f"{path} does not contain an assembly document.")
    return document
