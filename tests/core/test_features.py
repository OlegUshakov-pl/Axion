"""Feature history model and pure-Python validation."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.part.features import (
    BOOLEAN_OPERATIONS,
    CONSTRUCTION_FEATURES,
    FEATURE_TYPES,
    is_construction,
    validate_feature,
    validate_history,
)


def test_known_feature_types() -> None:
    assert {"extrude", "revolve", "hole", "fillet", "chamfer", "pattern", "mirror"} <= FEATURE_TYPES
    assert {"workplane", "workaxis", "sketch"} <= CONSTRUCTION_FEATURES
    assert BOOLEAN_OPERATIONS == {"new", "join", "cut", "intersect"}


def test_validate_feature_accepts_minimal_record() -> None:
    record = validate_feature({"id": "f1", "type": "extrude", "params": {"distance": 5}})
    assert record["id"] == "f1"
    assert record["type"] == "extrude"


@pytest.mark.parametrize("feature", [
    {"id": "", "type": "extrude"},
    {"id": "f1"},
    {"id": "f1", "type": "unknown"},
    {"id": "f1", "type": "extrude", "params": []},
    {"id": "f1", "type": "extrude", "suppressed": "yes"},
    {"id": "f1", "type": "extrude", "params": {"operation": "fuse"}},
])
def test_validate_feature_rejects_bad_records(feature) -> None:
    with pytest.raises(ValidationError):
        validate_feature(feature)


def test_validate_history_checks_duplicates_and_rollback() -> None:
    features = [{"id": "a", "type": "extrude"}, {"id": "b", "type": "fillet"}]
    assert [f["id"] for f in validate_history(features, rollback_index=1)] == ["a", "b"]
    with pytest.raises(ValidationError, match="Duplicate feature id"):
        validate_history([{"id": "a", "type": "extrude"}, {"id": "a", "type": "fillet"}])
    with pytest.raises(ValidationError, match="rollbackIndex"):
        validate_history(features, rollback_index=5)
    with pytest.raises(ValidationError, match="features must be a list"):
        validate_history({"not": "a list"})


def test_construction_classification() -> None:
    assert is_construction({"type": "workplane"})
    assert not is_construction({"type": "extrude"})
