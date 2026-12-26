"""Sprint 2 (4.5): acceptance tests E-H with the optional OCCT kernel.

All tests require the real kernel; they skip with a clear reason when it is
not installed (no fake green).
"""
from __future__ import annotations

import pytest

from axion.core import PartDocument, kernel, load, save
from axion.core.drawing import hlr_project

pytestmark = pytest.mark.skipif(not kernel.available(), reason="optional OCCT kernel not installed")


def rectangle(width: float, height: float) -> dict:
    return {
        "type": "polyline", "closed": True,
        "points": [[0, 0, 0], [width, 0, 0], [width, height, 0], [0, height, 0]],
    }


def bracket() -> PartDocument:
    """Sketch1 -> Pad -> Sketch2 on top face -> Pocket -> Hole -> Fillet."""
    top = {"type": "workplane", "origin": [0, 0, 10], "x": [1, 0, 0], "y": [0, 1, 0]}
    return PartDocument(
        name="Bracket",
        parameters=[
            {"name": "Width", "expression": "60", "unit": "mm", "comment": ""},
            {"name": "Depth", "expression": "40", "unit": "mm", "comment": ""},
            {"name": "d1", "expression": "Width", "unit": "mm", "comment": ""},
            {"name": "d2", "expression": "Depth", "unit": "mm", "comment": ""},
        ],
        sketches=[
            {"id": "s1", "name": "Sketch1", "plane": {"type": "xy"},
             "entities": [{"id": "r1", "type": "POLYLINE", "closed": True,
                           "points": [[0, 0, 0], ["Width", 0, 0], ["Width", "Depth", 0], [0, "Depth", 0]]}],
             "dimensions": [
                 {"id": "dim1", "type": "distance", "name": "d1", "value": "Width", "driving": True},
                 {"id": "dim2", "type": "distance", "name": "d2", "value": "Depth", "driving": True}]},
            {"id": "s2", "name": "Sketch2", "plane": top,
             "entities": [{"id": "r2", "type": "POLYLINE",
                           "points": rectangle(20, 20)["points"], "closed": True}],
             "dimensions": []},
        ],
        features=[
            {"id": "pad", "type": "extrude", "name": "Pad", "params": {
                "sketch": "s1", "profile": 0, "vector": [0, 0, 10],
                "distance": 10, "operation": "new"}},
            {"id": "pocket", "type": "extrude", "name": "Pocket", "params": {
                "sketch": "s2", "profile": 0, "profile_geometry": rectangle(20, 20),
                "vector": [0, 0, -4], "distance": 4, "operation": "cut", "target": "Pad"}},
            {"id": "hole", "type": "hole", "name": "Hole", "params": {
                "points": [[10, 10, 10]], "diameter": 5, "depth": 10,
                "direction": [0, 0, -1], "operation": "cut"}},
        ],
    )


def bracket_with_fillet() -> PartDocument:
    """Add a fillet on a stable edge of the rebuilt bracket (Test F)."""
    part = bracket()
    baseline = rebuild(part)
    assert baseline.bodies, baseline.errors
    body = baseline.bodies[0]
    # A vertical corner at x=y=0 stays put when Width/Depth change.
    index = min(range(len(body["edges"])),
                key=lambda i: sum(abs(body["edges"][i]["center"][k] - target) ** 2
                                  for k, target in enumerate((0.0, 0.0, 5.0))))
    reference = {"id": body["edgeIds"][index], "fingerprint": body["edges"][index]["fingerprint"]}
    part.features.append({"id": "fillet", "type": "fillet", "name": "Fillet",
                          "params": {"radius": 1, "edges": [reference], "body": "Pad"}})
    return part


def rebuild(part: PartDocument):
    result = part.rebuild(use_cache=False)
    assert result.kernel_available, result.errors
    return result


def test_e_bracket_round_trip_and_parameter_rebuild(tmp_path) -> None:
    part = bracket_with_fillet()
    first = rebuild(part)
    assert first.features[0]["status"] == "built"
    assert len(first.bodies) == 1
    original_volume = first.bodies[0]["volume"]
    assert original_volume > 0

    first = rebuild(part)
    assert all(item["status"] == "built" for item in first.features), first.features
    original_volume = first.bodies[0]["volume"]

    path = save(part, tmp_path / "bracket.axprt")
    restored = load(path)
    assert isinstance(restored, PartDocument)
    assert [f["id"] for f in restored.features] == ["pad", "pocket", "hole", "fillet"]
    restored.edit_parameter("Width", "80")
    rebuilt = rebuild(restored)
    assert all(item["status"] == "built" for item in rebuilt.features), rebuilt.features
    assert rebuilt.bodies[0]["volume"] > original_volume

    # Drawing generated from the rebuilt native body still opens.
    view = hlr_project([rebuilt.bodies[0]], direction="iso")
    assert view["visibleEdgeCount"] >= 1
    assert view["visible"]


def test_f_failed_fillet_is_local_and_recoverable() -> None:
    part = bracket_with_fillet()
    baseline = rebuild(part)
    assert all(item["status"] == "built" for item in baseline.features), baseline.features
    good_volume = baseline.bodies[0]["volume"]

    part.features[-1]["params"]["radius"] = 1e6
    failed = rebuild(part)
    assert failed.features[-1]["status"] == "error"
    assert failed.features[-1]["error"]
    # Earlier features remain successful; the model is still visible.
    assert all(item["status"] == "built" for item in failed.features[:-1])
    assert failed.bodies

    part.features[-1]["params"]["radius"] = 1
    recovered = rebuild(part)
    assert all(item["status"] == "built" for item in recovered.features), recovered.features
    assert abs(recovered.bodies[0]["volume"] - good_volume) < 1e-3


def test_g_rollback_shows_only_features_up_to_marker() -> None:
    part = bracket_with_fillet()
    full = rebuild(part)
    assert all(item["status"] == "built" for item in full.features), full.features
    full_volume = full.bodies[0]["volume"]

    part.set_rollback(1)
    partial = rebuild(part)
    assert partial.rollback_index == 1
    assert [item["status"] for item in partial.features] == ["built", "rollback", "rollback", "rollback"]
    assert partial.bodies[0]["volume"] > full_volume

    part.set_rollback(None)
    restored = rebuild(part)
    assert abs(restored.bodies[0]["volume"] - full_volume) < 1e-3


def test_h_suppress_hole_removes_it_and_unsuppress_restores() -> None:
    part = bracket_with_fillet()
    full = rebuild(part)
    assert all(item["status"] == "built" for item in full.features), full.features
    with_hole = full.bodies[0]["volume"]

    part.features[2]["suppressed"] = True
    without = rebuild(part)
    assert without.features[2]["status"] == "skipped"
    assert without.bodies[0]["volume"] > with_hole

    part.features[2]["suppressed"] = False
    restored = rebuild(part)
    assert all(item["status"] == "built" for item in restored.features), restored.features
    assert abs(restored.bodies[0]["volume"] - with_hole) < 1e-3
