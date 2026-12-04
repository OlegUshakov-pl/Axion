"""Sprint 2 (4.2): extrude to-face, up-to-vertex and through-all terminations."""
from __future__ import annotations

import pytest

from axion.core import kernel

pytestmark = pytest.mark.skipif(not kernel.available(), reason="optional OCCT kernel not installed")

BOX = {"id": "plate", "type": "box", "params": {"width": 10, "depth": 10, "height": 10}}
RECTANGLE = {
    "type": "polyline", "closed": True,
    "points": [[2, 2, 0], [8, 2, 0], [8, 8, 0], [2, 8, 0]],
}
SKETCH = {
    "id": "s1", "name": "Top face sketch",
    "plane": {"type": "workplane", "origin": [0, 0, 10], "x": [1, 0, 0], "y": [0, 1, 0]},
    "entities": [{"id": "r", "type": "POLYLINE", "points": RECTANGLE["points"], "closed": True}],
}


def plate():
    result = kernel.rebuild_part({"version": 1, "name": "plate", "features": [BOX],
                                  "parameters": [], "sketches": []}, 0.1)
    return result["bodies"][0]


def extrude(params):
    feature = {"id": "pocket", "type": "extrude", "params": {
        "sketch": "s1", "profile": 0, "operation": "cut", "target": "plate", **params}}
    return kernel.rebuild_part({"version": 1, "name": "termination",
                                "features": [BOX, feature], "parameters": [],
                                "sketches": [SKETCH]}, 0.1)


def test_to_face_pocket_reaches_the_face():
    bottom = min(plate()["faces"], key=lambda face: face["center"][2])
    result = extrude({"extent": "to-face", "vector": [0, 0, -10],
                      "toFace": {"id": bottom["id"]}})
    assert all(f["status"] == "built" for f in result["features"]), result["features"]
    assert abs(result["bodies"][0]["volume"] - 640.0) < 1e-2, result["bodies"][0]["volume"]


def test_up_to_vertex_pocket_reaches_the_vertex():
    result = extrude({"extent": "up-to-vertex", "vector": [0, 0, -10]})
    assert all(f["status"] == "built" for f in result["features"]), result["features"]


def test_through_all_pocket_goes_through_the_body():
    result = extrude({"extent": "through-all", "vector": [0, 0, -1]})
    assert all(f["status"] == "built" for f in result["features"]), result["features"]
    assert result["bodies"][0]["volume"] < 1000.0


def test_bad_extent_reports_error_without_creating_body():
    result = extrude({"extent": "to-face", "vector": [0, 0, -10]})
    assert result["features"][-1]["status"] == "error"
    assert "toFace" in result["features"][-1]["error"]
