"""Sprint 2 (4.2): typed extrude termination options."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.part import ExtrudeFeature, feature_from_dict


def test_to_face_round_trip():
    feature = ExtrudeFeature(id="e", distance=10, vector=[0, 0, -10],
                             extent="to-face", to_face={"id": "f1"}, target="body1")
    feature.validate()
    data = feature.to_dict()
    assert data["params"]["extent"] == "to-face"
    assert data["params"]["toFace"] == {"id": "f1"}
    assert feature_from_dict(data).to_dict() == data


def test_up_to_vertex_round_trip():
    feature = ExtrudeFeature(id="e", distance=10, vector=[0, 0, -10],
                             extent="up-to-vertex", to_vertex={"index": 2})
    feature.validate()
    assert feature_from_dict(feature.to_dict()).extent == "up-to-vertex"


def test_through_all_and_to_next():
    for extent in ("through-all", "to-next"):
        feature = ExtrudeFeature(id="e", distance=10, extent=extent)
        feature.validate()
        assert feature_from_dict(feature.to_dict()).extent == extent


def test_invalid_extent_is_rejected():
    with pytest.raises(ValidationError):
        ExtrudeFeature(id="e", extent="to-moon").validate()
    with pytest.raises(ValidationError):
        ExtrudeFeature(id="e", extent="to-face", to_face="f1").validate()
