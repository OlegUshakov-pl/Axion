"""Sprint 2 (4.2): typed feature options."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.part import ChamferFeature, ExtrudeFeature, HoleFeature, RevolveFeature, feature_from_dict


def test_extrude_midplane_alias_and_two_sided() -> None:
    e = ExtrudeFeature(id="e", midplane=True, distance=5)
    e.validate()
    assert e.to_dict()["params"]["symmetric"] is True
    t = ExtrudeFeature(id="e2", two_sided=True, distance=5, direction="one")
    assert t.to_dict()["params"]["direction"] == "both"   # two-sided
    # symmetric wins over two-sided
    s = ExtrudeFeature(id="e3", symmetric=True, two_sided=True, distance=5)
    assert s.to_dict()["params"]["symmetric"] is True and s.to_dict()["params"]["direction"] == "symmetric"
    # round-trip
    assert feature_from_dict(e.to_dict()).to_dict() == e.to_dict()


def test_revolve_symmetric() -> None:
    r = RevolveFeature(id="r", sketch="s", angle=90, symmetric=True)
    r.validate()
    assert r.to_dict()["params"]["symmetric"] is True
    assert feature_from_dict(r.to_dict()).symmetric is True
    with pytest.raises(ValidationError):
        RevolveFeature(id="r", angle=400).validate()


def test_hole_through_all() -> None:
    h = HoleFeature(id="h", points=[[0, 0, 0]], diameter=5, through_all=True)  # depth not required
    h.validate()
    assert h.to_dict()["params"].get("throughAll") is True
    # blind still requires positive depth
    with pytest.raises(ValidationError):
        HoleFeature(id="h", points=[[0, 0, 0]], diameter=5, depth=0).validate()
    assert feature_from_dict(h.to_dict()).through_all is True


def test_chamfer_distance_angle() -> None:
    c = ChamferFeature(id="c", distance=2, mode="distance-angle", angle=45)
    c.validate()
    p = c.to_dict()["params"]
    assert p["mode"] == "distance-angle" and p["angle"] == 45 and p["distance"] == 2
    assert feature_from_dict(c.to_dict()).mode == "distance-angle"
    # distance-distance default still works
    ChamferFeature(id="c2", distance=1, distance2=2).validate()
    with pytest.raises(ValidationError):
        ChamferFeature(id="c3", mode="distance-angle", distance=1, angle=200).validate()
