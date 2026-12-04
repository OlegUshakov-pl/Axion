"""Sprint 2 (4.3): End-of-Part rollback on PartDocument."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.part import PartDocument

FEATS = [
    {"id": "f1", "type": "extrude", "sketch_id": "s1", "params": {"depth": 10}},
    {"id": "f2", "type": "fillet", "params": {"radius": 1}},
    {"id": "f3", "type": "hole", "sketch_id": "s2", "params": {}},
]


def _part() -> PartDocument:
    return PartDocument(name="P", features=[dict(f) for f in FEATS])


def test_default_rollback_none_all_features() -> None:
    p = _part()
    assert p.rollback_index is None
    assert p.to_dict()["data"]["rollbackIndex"] is None


def test_set_rollback_and_round_trip() -> None:
    p = _part()
    p.set_rollback(1)
    assert p.rollback_index == 1
    data = p.to_dict()
    assert data["data"]["rollbackIndex"] == 1
    p2 = PartDocument.from_dict(data)
    assert p2.rollback_index == 1
    p.set_rollback(None)
    assert p.rollback_index is None


def test_illegal_rollback_rejected() -> None:
    p = _part()
    with pytest.raises(ValidationError):
        p.set_rollback(99)        # out of range
    with pytest.raises(ValidationError):
        p.set_rollback(-5)
    assert p.rollback_index is None   # unchanged on rejection


def test_rebuild_reads_rollback_index() -> None:
    p = _part()
    p.set_rollback(0)
    result = p.rebuild(use_cache=False)
    assert result.rollback_index == 0
