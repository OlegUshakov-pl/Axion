"""Tests for the shared Axion document model."""
from __future__ import annotations

import uuid

import pytest

from axion.core import (
    AssemblyDocument,
    DrawingDocument,
    PartDocument,
    SUPPORTED_SCHEMA_VERSION,
    UnsupportedSchemaError,
    ValidationError,
)


def test_default_identity_and_metadata() -> None:
    document = PartDocument(name="Bracket", units="mm")
    assert uuid.UUID(document.uuid)
    assert document.document_type == "part"
    assert document.extension == ".axprt"
    assert document.schema_version == SUPPORTED_SCHEMA_VERSION
    assert document.metadata == {
        "title": "", "author": "", "description": "", "custom": {}
    }
    assert document.created == document.modified
    assert document.features == []


def test_metadata_is_copied_and_nested_custom_is_isolated() -> None:
    custom = {"drawing": "A3"}
    document = DrawingDocument(
        name="Sheet",
        metadata={"title": "Plan", "author": "A", "description": "D", "custom": custom},
    )
    custom["drawing"] = "changed"
    assert document.metadata["custom"] == {"drawing": "A3"}
    assert document.metadata["title"] == "Plan"


def test_to_dict_from_dict_round_trip() -> None:
    original = PartDocument(
        name="Bracket",
        units="cm",
        metadata={"title": "T", "custom": {"k": "v"}},
        features=[{"id": "f1", "type": "extrude", "params": {"distance": 10}}],
        sketches=[{"id": "s1", "plane": "XY"}],
        parameters=[{"name": "w", "expression": "60"}],
        bodies=[{"id": "b1", "volume": 1.5}],
    )
    restored = PartDocument.from_dict(original.to_dict())
    assert restored.uuid == original.uuid
    assert restored.name == original.name
    assert restored.units == "cm"
    assert restored.features == original.features
    assert restored.sketches == original.sketches
    assert restored.parameters == original.parameters
    assert restored.bodies == original.bodies
    assert restored.metadata == original.metadata
    assert restored.validate() is None


def test_unknown_fields_are_ignored() -> None:
    data = PartDocument(name="P").to_dict()
    data["futureField"] = {"anything": True}
    data["data"]["futurePayload"] = [1, 2, 3]
    restored = PartDocument.from_dict(data)
    assert restored.name == "P"
    assert "futureField" not in restored.to_dict()


def test_schema_version_newer_than_supported_is_rejected() -> None:
    data = PartDocument(name="P").to_dict()
    data["schemaVersion"] = SUPPORTED_SCHEMA_VERSION + 1
    with pytest.raises(UnsupportedSchemaError, match="newer than the supported version"):
        PartDocument.from_dict(data)


def test_wrong_document_type_is_rejected() -> None:
    data = DrawingDocument(name="D").to_dict()
    with pytest.raises(ValidationError, match="Expected a part document"):
        PartDocument.from_dict(data)


@pytest.mark.parametrize(
    "kwargs,message",
    [
        ({"name": ""}, "non-empty"),
        ({"name": "Valid", "units": "parsec"}, "Unsupported units"),
        ({"name": "Valid", "uuid": "not-a-uuid"}, "RFC 4122"),
        ({"name": "Valid", "metadata": {"title": 5}}, "metadata.title"),
        ({"name": "Valid", "thumbnail": b"not png"}, "PNG"),
    ],
)
def test_constructor_validation(kwargs: dict, message: str) -> None:
    with pytest.raises(ValidationError, match=message):
        PartDocument(**kwargs)


def test_payload_validation_rejects_wrong_types() -> None:
    document = AssemblyDocument(name="A", components=[{"id": "c1"}])
    assert document.validate() is None
    document.constraints = [{"type": "mate"}]
    with pytest.raises(ValidationError, match="constraints\\[0\\].id"):
        document.validate()


def test_touch_keeps_a_valid_timestamp() -> None:
    document = DrawingDocument(name="D")
    document.touch()
    assert document.modified >= document.created
    assert document.validate() is None
