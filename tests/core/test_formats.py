"""Tests for native ``.axprt`` / ``.axasm`` / ``.axdrw`` documents."""
from __future__ import annotations

import json
import zipfile

import pytest

from axion.core import (
    AssemblyDocument,
    DrawingDocument,
    FormatError,
    PartDocument,
    UnsupportedSchemaError,
    load,
    save,
)
from axion.core.formats.common import (
    APPLICATION,
    APPLICATION_VERSION,
    DOCUMENT_ENTRY,
    MANIFEST_ENTRY,
    THUMBNAIL_ENTRY,
)

PNG = b"\x89PNG\r\n\x1a\n" + b"minimal test payload"


def _builders():
    return [
        (
            PartDocument(
                name="Bracket",
                features=[{"id": "f1", "type": "extrude"}],
                parameters=[{"name": "w", "expression": "60"}],
            ),
            ".axprt",
        ),
        (
            AssemblyDocument(
                name="Assembly1",
                components=[{"id": "c1", "part": "bracket.axprt"}],
                constraints=[{"id": "m1", "type": "coaxial"}],
            ),
            ".axasm",
        ),
        (
            DrawingDocument(
                name="Drawing1",
                sheets=[{"id": "sheet1"}],
                entities=[{"id": "e1", "type": "LINE"}],
                layers=[{"id": "0"}],
            ),
            ".axdrw",
        ),
    ]


def _write_zip(path, manifest: dict, payload: dict, thumbnail: bytes | None = None) -> None:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST_ENTRY, json.dumps(manifest))
        archive.writestr(DOCUMENT_ENTRY, json.dumps(payload))
        if thumbnail is not None:
            archive.writestr(THUMBNAIL_ENTRY, thumbnail)


def _source_zip(tmp_path):
    document = PartDocument(name="P")
    path = save(document, tmp_path / "source.axprt")
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read(MANIFEST_ENTRY))
        payload = json.loads(archive.read(DOCUMENT_ENTRY))
    return path, manifest, payload


@pytest.mark.parametrize("document,extension", _builders())
def test_round_trip(document, extension: str, tmp_path) -> None:
    path = save(document, tmp_path / f"doc{extension}")
    assert path.suffix == extension
    restored = load(path)
    assert type(restored) is type(document)
    assert restored.to_dict() == document.to_dict()


@pytest.mark.parametrize("document,extension", _builders())
def test_manifest_is_consistent(document, extension: str, tmp_path) -> None:
    path = save(document, tmp_path / f"doc{extension}")
    with zipfile.ZipFile(path) as archive:
        assert set(archive.namelist()) == {MANIFEST_ENTRY, DOCUMENT_ENTRY}
        manifest = json.loads(archive.read(MANIFEST_ENTRY))
        payload = json.loads(archive.read(DOCUMENT_ENTRY))
    assert manifest == {
        "format": "axion",
        "type": document.document_type,
        "schemaVersion": document.schema_version,
        "uuid": document.uuid,
        "units": document.units,
        "created": document.created,
        "modified": document.modified,
        "application": APPLICATION,
        "applicationVersion": APPLICATION_VERSION,
    }
    assert payload["documentType"] == document.document_type


def test_extension_is_inferred_from_document_type(tmp_path) -> None:
    path = save(PartDocument(name="P"), tmp_path / "bracket")
    assert path.name == "bracket.axprt"
    assert load(path).name == "P"


def test_mismatched_and_unknown_extensions_are_rejected(tmp_path) -> None:
    with pytest.raises(FormatError, match="does not match"):
        save(PartDocument(name="P"), tmp_path / "part.axdrw")
    with pytest.raises(FormatError, match="Unsupported extension"):
        save(PartDocument(name="P"), tmp_path / "part.txt")


def test_thumbnail_round_trip(tmp_path) -> None:
    document = DrawingDocument(name="D", thumbnail=PNG)
    path = save(document, tmp_path / "drawing.axdrw")
    with zipfile.ZipFile(path) as archive:
        assert archive.read(THUMBNAIL_ENTRY) == PNG
    assert load(path).thumbnail == PNG


def test_unknown_fields_in_document_json_are_ignored(tmp_path) -> None:
    _, manifest, payload = _source_zip(tmp_path)
    payload["futureField"] = 42
    payload["data"]["futurePayload"] = {"x": 1}
    path = tmp_path / "future.axprt"
    _write_zip(path, manifest, payload)
    assert load(path).name == "P"


def test_newer_schema_version_is_a_hard_error(tmp_path) -> None:
    _, manifest, payload = _source_zip(tmp_path)
    manifest["schemaVersion"] = 2
    payload["schemaVersion"] = 2
    path = tmp_path / "future.axprt"
    _write_zip(path, manifest, payload)
    with pytest.raises(UnsupportedSchemaError, match="newer than the supported version"):
        load(path)


@pytest.mark.parametrize(
    "change,message",
    [
        (lambda m, p: m.update(uuid="00000000-0000-0000-0000-000000000001"), "uuid"),
        (lambda m, p: m.update(units="cm"), "units"),
        (lambda m, p: m.update(type="drawing"), "type"),
        (lambda m, p: p.update(documentType="drawing"), "documentType"),
    ],
)
def test_manifest_mismatches_are_rejected(change, message: str, tmp_path) -> None:
    _, manifest, payload = _source_zip(tmp_path)
    change(manifest, payload)
    path = tmp_path / "mismatch.axprt"
    _write_zip(path, manifest, payload)
    with pytest.raises(FormatError, match=message):
        load(path)


def test_broken_containers_are_rejected(tmp_path) -> None:
    broken = tmp_path / "broken.axprt"
    broken.write_bytes(b"not a zip")
    with pytest.raises(FormatError, match="not a valid Axion ZIP"):
        load(broken)

    no_manifest = tmp_path / "no-manifest.axprt"
    with zipfile.ZipFile(no_manifest, "w") as archive:
        archive.writestr(DOCUMENT_ENTRY, "{}")
    with pytest.raises(FormatError, match="Missing manifest.json"):
        load(no_manifest)


def test_legacy_kcad_is_opened_through_load(tmp_path) -> None:
    legacy = {
        "format": "kestrel-cad", "version": 4, "name": "Legacy sheet",
        "units": "mm", "entities": [], "layers": [{"id": "0"}],
    }
    path = tmp_path / "legacy.kcad"
    path.write_text(json.dumps(legacy), encoding="utf-8")
    document = load(path)
    assert isinstance(document, DrawingDocument)
    assert document.name == "Legacy sheet"
    assert document.legacy["format"] == "kestrel-cad"
