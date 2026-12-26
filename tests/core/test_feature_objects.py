"""Typed core feature objects round-trip and validate without a kernel."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.part import (
    ChamferFeature,
    ExtrudeFeature,
    Feature,
    FilletFeature,
    HoleFeature,
    RevolveFeature,
    ShellFeature,
    feature_from_dict,
    rebuild,
    validate_history,
)


def test_extrude_object_round_trip_and_validation() -> None:
    feature = ExtrudeFeature(id="f1", sketch="s1", distance=5, direction="symmetric", operation="cut")
    feature.validate()
    data = feature.to_dict()
    assert data["type"] == "extrude" and data["params"]["operation"] == "cut"
    restored = feature_from_dict(data)
    assert isinstance(restored, ExtrudeFeature) and restored.distance == 5 and restored.direction == "symmetric"
    with pytest.raises(ValidationError, match="direction"):
        ExtrudeFeature(id="x", direction="sideways").validate()
    with pytest.raises(ValidationError, match="nonzero"):
        ExtrudeFeature(id="x", vector=[0, 0, 0]).validate()


def test_revolve_object() -> None:
    feature = RevolveFeature(id="r", profile={"outer": []}, angle=90, axis_start=[0, 0, 0], axis_end=[1, 0, 0])
    feature.validate()
    assert feature.to_dict()["params"]["angle"] == 90
    with pytest.raises(ValidationError, match="angle"):
        RevolveFeature(id="r", angle=0).validate()
    with pytest.raises(ValidationError, match="differ"):
        RevolveFeature(id="r", axis_start=[0, 0, 0], axis_end=[0, 0, 0]).validate()


def test_hole_object_counterbore_countersink() -> None:
    simple = HoleFeature(id="h", points=[[0, 0, 0]], diameter=4, depth=8)
    simple.validate(); assert simple.to_dict()["params"]["type"] == "simple"
    bore = HoleFeature(id="h", points=[[0, 0, 0]], diameter=4, depth=8, hole_type="counterbore", head_diameter=7, head_depth=3)
    bore.validate(); assert bore.to_dict()["params"]["headDiameter"] == 7
    sink = HoleFeature(id="h", points=[[0, 0, 0]], diameter=4, depth=8, hole_type="countersink", head_diameter=8, angle=90)
    sink.validate(); assert sink.to_dict()["params"]["angle"] == 90
    with pytest.raises(ValidationError, match="Counterbore diameter must exceed"):
        HoleFeature(id="h", points=[[0, 0, 0]], diameter=4, depth=8, hole_type="counterbore", head_diameter=4, head_depth=3).validate()
    with pytest.raises(ValidationError, match="must join, cut or intersect"):
        HoleFeature(id="h", points=[[0, 0, 0]], diameter=4, depth=8, operation="new").validate()


def test_fillet_chamfer_shell_objects() -> None:
    FilletFeature(id="f", radius=2, edges=["e1"]).validate()
    ChamferFeature(id="c", distance=1, distance2=2).validate()
    ShellFeature(id="s", thickness=1.5, faces=["face1"]).validate()
    with pytest.raises(ValidationError, match="radius"):
        FilletFeature(id="f", radius=0).validate()
    with pytest.raises(ValidationError, match="nonzero"):
        ShellFeature(id="s", thickness=0).validate()
    with pytest.raises(ValidationError, match="second distance"):
        ChamferFeature(id="c", distance=1, distance2=-1).validate()


def test_feature_from_dict_and_generic_passthrough() -> None:
    assert isinstance(feature_from_dict({"id": "f", "type": "extrude", "params": {"distance": 3}}), ExtrudeFeature)
    assert isinstance(feature_from_dict({"id": "b", "type": "box", "params": {}}), Feature)
    assert isinstance(feature_from_dict({"id": "w", "type": "workplane", "params": {}}), Feature)


def test_validate_history_accepts_typed_objects() -> None:
    history = validate_history([ExtrudeFeature(id="a", distance=1), FilletFeature(id="b", radius=1)])
    assert [entry["type"] for entry in history] == ["extrude", "fillet"]
    assert [entry["id"] for entry in history] == ["a", "b"]
