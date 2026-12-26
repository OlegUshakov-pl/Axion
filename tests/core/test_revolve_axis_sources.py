"""Sprint 2 (4.2): revolve axis from sketch line, origin axis and work axis."""
from __future__ import annotations

import pytest

from axion.core import kernel

pytestmark = pytest.mark.skipif(not kernel.available(), reason="optional OCCT kernel not installed")

RECT = {
    "type": "polyline", "closed": True,
    "points": [[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
}
SKETCH = {
    "id": "s1", "name": "Section", "plane": {"type": "xy"},
    "entities": [
        {"id": "profile", "type": "POLYLINE", "points": [[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]], "closed": True},
        {"id": "axis-line", "type": "LINE", "points": [[20, 0, 0], [20, 10, 0]], "construction": True},
    ],
    "constraints": [], "projected": [],
}


def revolve(params, sketches=None):
    feature = {"id": "r", "type": "revolve", "params": {
        "sketch": "s1", "profile": 0, "angle": 360, "operation": "new", **params}}
    return kernel.rebuild_part({"version": 1, "name": "axis",
                                "features": [feature], "parameters": [],
                                "sketches": sketches if sketches is not None else [SKETCH]}, 0.1)


def test_origin_axis():
    for axis in ("y",):
        result = revolve({"axisSource": "origin", "axis": axis})
        assert all(f["status"] == "built" for f in result["features"]), result["features"]
        assert result["bodies"][0]["volume"] > 0


def test_sketch_line_axis():
    result = revolve({"axisSource": "sketch_line", "axis": "axis-line"})
    assert all(f["status"] == "built" for f in result["features"]), result["features"]
    assert result["bodies"][0]["volume"] > 0

    bad = revolve({"axisSource": "sketch_line", "axis": "missing"})
    assert bad["features"][0]["status"] == "error"


def test_work_axis():
    work = {"id": "axis1", "type": "workaxis",
            "params": {"origin": [0, 0, 0], "direction": [0, 1, 0]}}
    request = {"version": 1, "name": "axis", "features": [
        {"id": "r", "type": "revolve", "params": {
            "sketch": "s1", "profile": 0, "angle": 360, "operation": "new",
            "axisSource": "work_axis", "axis": "axis1",
            "workFeatures": [work]}}],
        "parameters": [], "sketches": [SKETCH], "workFeatures": [work]}
    result = kernel.rebuild_part(request, 0.1)
    assert all(f["status"] == "built" for f in result["features"]), result["features"]
    assert result["bodies"][0]["volume"] > 0
