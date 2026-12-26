"""Structural migration from the legacy ``.kcad`` format (versions 1-4).

Migration is deliberately non-destructive: the complete legacy record is kept
in ``data.legacy`` so a later phase can translate fields without losing
information. The on-disk identifier ``kestrel-cad`` is kept as-is; changing it
would break the existing editor.
"""
from __future__ import annotations

import json
import os
from collections.abc import Mapping
from copy import deepcopy
from pathlib import Path

from axion.core.assembly import AssemblyDocument
from axion.core.document import Document
from axion.core.drawing import DrawingDocument
from axion.core.errors import FormatError
from axion.core.part import PartDocument

LEGACY_FORMAT = "kestrel-cad"
LEGACY_VERSIONS = (1, 2, 3, 4)
MAX_FILE_BYTES = 64 * 1024 * 1024
ANNOTATION_TYPES = frozenset({
    "TEXT", "MTEXT", "DIMENSION", "DIMALIGNED", "HATCH", "LEADER",
    "POSITION", "TABLE", "ATTDEF", "ATTRIB",
})


def _read_source(source: object) -> dict:
    if isinstance(source, Mapping):
        return deepcopy(dict(source))
    if isinstance(source, (bytes, bytearray)):
        try:
            text = bytes(source).decode("utf-8")
        except UnicodeDecodeError as error:
            raise FormatError("Legacy project contains invalid UTF-8 text.") from error
    elif isinstance(source, (str, os.PathLike)):
        path = Path(source).expanduser()
        try:
            is_file = path.is_file()
        except OSError:
            is_file = False
        if is_file:
            if path.stat().st_size > MAX_FILE_BYTES:
                raise FormatError("Legacy project exceeds the 64 MiB size limit.")
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError as error:
                raise FormatError("Legacy project contains invalid UTF-8 text.") from error
        elif isinstance(source, str) and source.lstrip().startswith("{"):
            text = source
        else:
            raise FileNotFoundError(f"Legacy project not found: {path}")
    else:
        raise FormatError("migrate_kcad() expects a path, JSON text, bytes or a dict.")
    try:
        data = json.loads(text)
    except UnicodeDecodeError as error:
        raise FormatError("Legacy project contains invalid UTF-8 text.") from error
    except json.JSONDecodeError as error:
        raise FormatError(f"Invalid legacy project JSON: {error}") from error
    if not isinstance(data, dict):
        raise FormatError("A legacy project must be a JSON object.")
    return data


def _mapping(value: object) -> dict:
    return deepcopy(dict(value)) if isinstance(value, Mapping) else {}


def _records(value: object) -> list:
    return deepcopy(list(value)) if isinstance(value, list) else []


def _ensure_ids(records: list, prefix: str) -> list:
    result = []
    for index, record in enumerate(records):
        item = deepcopy(dict(record)) if isinstance(record, Mapping) else {"value": record}
        if not isinstance(item.get("id"), str) or not item["id"]:
            item["id"] = f"{prefix}-{index}"
        result.append(item)
    return result


def _legacy_type(data: dict) -> str:
    declared = data.get("documentType", data.get("type"))
    if declared == "part":
        return "part"
    if declared == "assembly":
        return "assembly"
    if declared in ("drawing", "drawing2d"):
        return "drawing"
    if declared is not None:
        raise FormatError(f"Unknown legacy document type: {declared!r}.")

    part = _mapping(data.get("part"))
    if part.get("features"):
        return "part"
    spatial = _mapping(_mapping(data.get("production")).get("spatial"))
    if spatial.get("constraints"):
        return "assembly"
    return "drawing"


def _base_kwargs(data: dict) -> dict:
    metadata = _mapping(data.get("metadata"))
    units = data.get("units")
    if not isinstance(units, str) or not units:
        units = "mm"
    return {
        "name": str(data.get("name") or "Untitled"),
        "units": units,
        "metadata": metadata,
        "legacy": deepcopy(data),
    }


def migrate_kcad(source: object) -> Document:
    """Convert a legacy ``.kcad`` record into an in-memory Axion document.

    ``source`` may be a path, JSON text, bytes or an already-parsed dictionary.
    All legacy versions 1-4 are accepted.
    """
    data = _read_source(source)
    if data.get("format") != LEGACY_FORMAT:
        raise FormatError(
            f"Not a legacy {LEGACY_FORMAT} project (found {data.get('format')!r})."
        )
    version = data.get("version")
    if isinstance(version, bool) or not isinstance(version, int) or version not in LEGACY_VERSIONS:
        raise FormatError(f"Unsupported legacy project version: {version!r}.")

    kind = _legacy_type(data)
    common = _base_kwargs(data)
    entities = _ensure_ids(_records(data.get("entities")), "entity")
    common["camera"] = _mapping(data.get("camera")) or None
    source_document = _mapping(data.get("sourceDocument")) or None

    if kind == "part":
        part = _mapping(data.get("part"))
        bodies = [
            entity for entity in entities
            if isinstance(entity, Mapping) and entity.get("solid") is not None
        ]
        return PartDocument(
            **common,
            source_document=source_document,
            features=_ensure_ids(_records(part.get("features")), "feature"),
            sketches=_ensure_ids(_records(part.get("sketches")), "sketch"),
            parameters=_records(part.get("parameters")),
            bodies=bodies,
            work_features=_ensure_ids(_records(part.get("workFeatures")), "work"),
        )

    if kind == "assembly":
        production = _mapping(data.get("production"))
        spatial = _mapping(production.get("spatial"))
        components = [
            entity for entity in entities
            if isinstance(entity, Mapping) and (
                entity.get("type") == "INSERT" or entity.get("part") is not None
            )
        ]
        return AssemblyDocument(
            **common,
            components=_ensure_ids(components, "component"),
            constraints=_ensure_ids(_records(spatial.get("constraints")), "constraint"),
            parameters=_records(spatial.get("parameters") or production.get("parameters")),
            entities=entities,
        )

    production = _mapping(data.get("production"))
    annotations = [
        entity for entity in entities if entity.get("type") in ANNOTATION_TYPES
    ]
    return DrawingDocument(
        **common,
        source_document=source_document,
        sheets=_ensure_ids(
            _records(production.get("sheets") or production.get("layouts")), "sheet"
        ),
        views=_ensure_ids(_records(production.get("views")), "view"),
        entities=entities,
        layers=_ensure_ids(_records(data.get("layers")), "layer"),
        annotations=_ensure_ids(annotations, "annotation"),
        production=production,
    )
