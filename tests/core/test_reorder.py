"""Sprint 2 (4.3): legal / illegal feature reorder with dependency checks."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.part import PartDocument, feature_dependencies, validate_reorder

FEATURES = [
    {"id": "s1", "type": "sketch", "params": {}},
    {"id": "pad", "type": "extrude", "params": {"sketch": "s1", "distance": 10}},
    {"id": "hole", "type": "hole", "params": {"sketch": "s1", "body": "pad"}},
    {"id": "boss", "type": "box", "params": {"width": 5, "depth": 5, "height": 5}},
]


def test_dependency_extraction():
    assert feature_dependencies(FEATURES[1]) == {"s1"}
    assert feature_dependencies(FEATURES[2]) == {"s1", "pad"}
    assert feature_dependencies(FEATURES[3]) == set()


def test_legal_reorder_returns_new_list():
    result = validate_reorder(FEATURES, 3, 1)
    assert [item["id"] for item in result] == ["s1", "boss", "pad", "hole"]
    assert [item["id"] for item in FEATURES] == ["s1", "pad", "hole", "boss"]


def test_cannot_move_feature_before_its_sketch():
    with pytest.raises(ValidationError, match="depends on it"):
        validate_reorder(FEATURES, 1, 0)


def test_cannot_move_dependency_after_dependent():
    with pytest.raises(ValidationError, match="depends on it"):
        validate_reorder(FEATURES, 1, 2)


def test_cannot_move_hole_before_pad():
    with pytest.raises(ValidationError, match="depends on it"):
        validate_reorder(FEATURES, 2, 1)


def test_part_document_reordered_features_does_not_mutate_on_failure():
    part = PartDocument(name="P", features=[dict(f) for f in FEATURES])
    assert [f["id"] for f in part.reordered_features(3, 1)] == ["s1", "boss", "pad", "hole"]
    assert [f["id"] for f in part.features] == ["s1", "pad", "hole", "boss"]
    with pytest.raises(ValidationError):
        part.reordered_features(1, 0)
    assert [f["id"] for f in part.features] == ["s1", "pad", "hole", "boss"]


def test_rollback_moves_with_reordered_features():
    part = PartDocument(name="P", features=[dict(f) for f in FEATURES])
    part.set_rollback(2)
    part.apply_reorder(3, 0)
    assert [f["id"] for f in part.features] == ["boss", "s1", "pad", "hole"]
    assert part.rollback_index == 3
