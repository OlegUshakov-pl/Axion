"""Tests for structural migration of legacy ``.kcad`` documents."""
from __future__ import annotations

import json

import pytest

from axion.core import (
    AssemblyDocument,
    DrawingDocument,
    FormatError,
    PartDocument,
    load,
    migrate_kcad,
    save,
)


def legacy_part(version: int = 4) -> dict:
    return {
        "format": "kestrel-cad",
        "version": version,
        "documentType": "part",
        "name": "Bracket",
        "units": "mm",
        "part": {
            "version": 1,
            "features": [{"id": "f1", "type": "extrude", "params": {"distance": 10}}],
            "sketches": [{"id": "s1", "plane": "XY"}],
            "parameters": [{"name": "w", "expression": "60"}],
        },
        "entities": [
            {"id": "body1", "type": "MESH", "solid": {"provider": "OCCT", "volume": 1}}
        ],
    }


def legacy_assembly(version: int = 4) -> dict:
    return {
        "format": "kestrel-cad",
        "version": version,
        "name": "Assembly1",
        "units": "mm",
        "production": {
            "spatial": {
                "constraints": [{"id": "m1", "type": "coaxial"}],
                "parameters": [{"name": "gap", "expression": "5"}],
            }
        },
        "entities": [{"id": "inst1", "type": "INSERT", "block": "part1"}],
    }


def legacy_drawing(version: int = 4) -> dict:
    return {
        "format": "kestrel-cad",
        "version": version,
        "name": "Courtyard",
        "units": "mm",
        "production": {"layouts": [{"id": "A3"}], "schema": 2},
        "layers": [{"id": "0"}],
        "entities": [
            {"id": "e1", "type": "LINE"},
            {"id": "e2", "type": "TEXT", "text": "note"},
        ],
    }


@pytest.mark.parametrize("version", [1, 2, 3, 4])
def test_all_legacy_versions_are_accepted(version: int) -> None:
    document = migrate_kcad(legacy_drawing(version))
    assert isinstance(document, DrawingDocument)
    assert document.legacy["version"] == version


def test_explicit_part_type_and_payload_mapping() -> None:
    document = migrate_kcad(legacy_part())
    assert isinstance(document, PartDocument)
    assert document.name == "Bracket"
    assert document.features[0]["type"] == "extrude"
    assert document.sketches[0]["plane"] == "XY"
    assert document.parameters[0]["name"] == "w"
    assert document.bodies[0]["id"] == "body1"


def test_inferred_types_from_legacy_payloads() -> None:
    assert isinstance(migrate_kcad(legacy_part()), PartDocument)
    assert isinstance(migrate_kcad(legacy_assembly()), AssemblyDocument)
    assert isinstance(migrate_kcad(legacy_drawing()), DrawingDocument)


def test_assembly_spatial_mapping() -> None:
    document = migrate_kcad(legacy_assembly())
    assert isinstance(document, AssemblyDocument)
    assert document.constraints[0]["type"] == "coaxial"
    assert document.parameters[0]["name"] == "gap"
    assert document.components[0]["id"] == "inst1"


def test_drawing_annotation_and_sheet_mapping() -> None:
    document = migrate_kcad(legacy_drawing())
    assert isinstance(document, DrawingDocument)
    assert document.sheets[0]["id"] == "A3"
    assert [entry["type"] for entry in document.annotations] == ["TEXT"]
    assert document.legacy["format"] == "kestrel-cad"


def test_migrated_document_can_be_saved_as_native_format(tmp_path) -> None:
    document = migrate_kcad(legacy_part())
    path = save(document, tmp_path / "bracket.axprt")
    restored = load(path)
    assert isinstance(restored, PartDocument)
    assert restored.name == "Bracket"
    assert restored.legacy["format"] == "kestrel-cad"
    assert restored.features == document.features


def test_migration_accepts_path_and_json_text(tmp_path) -> None:
    path = tmp_path / "legacy.kcad"
    text = json.dumps(legacy_assembly())
    path.write_text(text, encoding="utf-8")
    from_path = migrate_kcad(path)
    from_text = migrate_kcad(text)
    assert isinstance(from_path, AssemblyDocument)
    assert from_path.to_dict()["data"] == from_text.to_dict()["data"]


def test_invalid_legacy_records_are_rejected() -> None:
    with pytest.raises(FormatError, match="Not a legacy"):
        migrate_kcad({"format": "axion", "version": 1})
    with pytest.raises(FormatError, match="Unsupported legacy project version"):
        migrate_kcad({**legacy_drawing(), "version": 5})
    with pytest.raises(FormatError, match="Unknown legacy document type"):
        migrate_kcad({**legacy_drawing(), "documentType": "unknown"})
