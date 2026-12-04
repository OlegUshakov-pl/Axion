"""Native assembly format (``.axasm``)."""
from __future__ import annotations

from pathlib import Path

from axion.core.assembly import AssemblyDocument
from axion.core.errors import FormatError
from axion.core.formats.common import load, save_assembly

save = save_assembly


def load_assembly(path: str | Path) -> AssemblyDocument:
    """Open an ``.axasm`` file and require an assembly document.

    Component paths are normalized relative to the assembly folder; broken
    links are reported on the returned document (not silently dropped).
    """
    source = Path(path).expanduser()
    document = load(source)
    if not isinstance(document, AssemblyDocument):
        raise FormatError(f"{path} does not contain an assembly document.")
    document.normalize_paths(source.parent)
    document.broken_links = document.resolve_paths(source.parent)  # type: ignore[attr-defined]
    return document


def save_assembly_document(document: AssemblyDocument, path: str | Path) -> Path:
    """Save an assembly with component paths stored relative to ``path``."""
    target = Path(path).expanduser()
    document.normalize_paths(target.parent)
    return save_assembly(document, target)
