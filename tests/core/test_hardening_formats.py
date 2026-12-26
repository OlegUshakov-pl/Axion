"""Sprint 4 (P1/P2): native document limits and UTF-8 error mapping."""
from __future__ import annotations

import json
import zipfile

import pytest

from axion.core import PartDocument, load, save
from axion.core.errors import FormatError
from axion.core.formats.common import (
    DOCUMENT_ENTRY,
    MANIFEST_ENTRY,
    MAX_UNCOMPRESSED_BYTES,
    MAX_ZIP_ENTRIES,
    THUMBNAIL_ENTRY,
)
from axion.core.formats.kcad import migrate_kcad


def native(tmp_path, **overrides):
    part = PartDocument(name="P", features=[], parameters=[], sketches=[])
    path = save(part, tmp_path / "part.axprt")
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read(MANIFEST_ENTRY))
        document = json.loads(archive.read(DOCUMENT_ENTRY))
    manifest.update(overrides)
    return path, manifest, document


def write_zip(path, manifest, document, entries=None):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST_ENTRY, json.dumps(manifest))
        archive.writestr(DOCUMENT_ENTRY, json.dumps(document))
        for name, payload in (entries or {}).items():
            archive.writestr(name, payload)


def test_rejects_too_many_zip_entries(tmp_path):
    path, manifest, document = native(tmp_path)
    entries = {f"extra-{index}.txt": b"x" for index in range(MAX_ZIP_ENTRIES)}
    write_zip(path, manifest, document, entries)
    with pytest.raises(FormatError, match="too many entries"):
        load(path)


def test_rejects_declared_uncompressed_size(tmp_path):
    path, manifest, document = native(tmp_path)
    document["name"] = "x" * (MAX_UNCOMPRESSED_BYTES + 1)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(DOCUMENT_ENTRY, json.dumps(document))
        archive.writestr(MANIFEST_ENTRY, json.dumps(manifest))
    with pytest.raises(FormatError, match="uncompressed size limit"):
        load(path)


def test_rejects_oversized_thumbnail(tmp_path):
    path, manifest, document = native(tmp_path)
    write_zip(path, manifest, document, {THUMBNAIL_ENTRY: b"x" * (8 * 1024 * 1024 + 1)})
    with pytest.raises(FormatError, match="Thumbnail exceeds"):
        load(path)


def test_rejects_nan_infinity_json_constants(tmp_path):
    path, manifest, document = native(tmp_path)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST_ENTRY, json.dumps(manifest))
        archive.writestr(DOCUMENT_ENTRY, '{"data": {"features": [], "sketches": [], "parameters": [], "bodies": [{"volume": NaN}]}, "name": "P", "units": "mm", "schemaVersion": 1}')
    with pytest.raises(FormatError, match="Invalid JSON"):
        load(path)


def test_invalid_utf8_kcad_is_format_error():
    with pytest.raises(FormatError, match="UTF-8"):
        migrate_kcad(b"\xff\xfe\x00bad")


def test_valid_round_trip_still_works(tmp_path):
    path, _, _ = native(tmp_path)
    assert isinstance(load(path), PartDocument)
