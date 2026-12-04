"""Sprint 2 (4.2): typed pattern and mirror feature objects."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.part import MirrorFeature, PatternFeature, feature_from_dict


def test_rectangular_pattern_round_trip():
    feature = PatternFeature(id="p", source="body1", count_x=3, count_y=2,
                             spacing_x=20, spacing_y=15)
    feature.validate()
    data = feature.to_dict()
    assert data["params"]["type"] == "rectangular"
    assert feature_from_dict(data).to_dict() == data


def test_circular_pattern_round_trip():
    feature = PatternFeature(id="p2", feature="f1", pattern_type="circular",
                             count=6, angle=180, axis_start=[1, 0, 0], axis_end=[1, 1, 0])
    feature.validate()
    data = feature.to_dict()
    assert data["params"]["type"] == "circular"
    assert feature_from_dict(data).count == 6


def test_pattern_rejects_invalid_options():
    with pytest.raises(ValidationError):
        PatternFeature(id="p").validate()                      # no source
    with pytest.raises(ValidationError):
        PatternFeature(id="p", source="b", pattern_type="radial").validate()
    with pytest.raises(ValidationError):
        PatternFeature(id="p", source="b", count_x=0).validate()
    with pytest.raises(ValidationError):
        PatternFeature(id="p", source="b", pattern_type="circular", count=1).validate()


def test_mirror_round_trip_and_validation():
    feature = MirrorFeature(id="m", source="body1", plane="YZ", origin=[5, 0, 0],
                            operation="join")
    feature.validate()
    data = feature.to_dict()
    assert data["params"]["plane"] == "YZ"
    assert feature_from_dict(data).to_dict() == data
    with pytest.raises(ValidationError):
        MirrorFeature(id="m").validate()
    with pytest.raises(ValidationError):
        MirrorFeature(id="m", source="b", plane="").validate()
