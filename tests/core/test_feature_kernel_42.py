"""Sprint 2 (4.2): real-kernel behaviour of feature options.

Uses the optional OCCT engine when installed; without it the tests skip
with a clear reason instead of reporting a false green (spec section 9.3).
"""
from __future__ import annotations

import math

import pytest

from axion.core import kernel

pytestmark = pytest.mark.skipif(not kernel.available(), reason="optional OCCT kernel not installed")

RECT = {
    "type": "polyline", "closed": True,
    "points": [[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
}
BOX = {"id": "b", "type": "box", "params": {"width": 10, "depth": 10, "height": 10}}


def rebuild(features):
    result = kernel.rebuild_part({"version": 1, "name": "feature-options",
                                  "features": features, "parameters": [], "sketches": []}, 0.1)
    return result


def built(result):
    return all(item["status"] == "built" for item in result["features"]), result["bodies"]


def test_extrude_directions_build_real_geometry():
    for direction, expected in (("one", 500.0), ("both", 1000.0),
                                ("symmetric", 1000.0), ("two-distances", 1000.0)):
        feature = {"id": "e", "type": "extrude", "params": {
            "profile": RECT, "distance": 5, "vector": [0, 0, 5],
            "direction": direction, "operation": "new"}}
        ok, bodies = built(rebuild([feature]))
        assert ok, (direction, rebuild([feature])["features"])
        assert len(bodies) == 1
        assert abs(bodies[0]["volume"] - expected) < 1e-4, (direction, bodies[0]["volume"])


def test_extrude_two_distances_honours_second_distance():
    feature = {"id": "e", "type": "extrude", "params": {
        "profile": RECT, "distance": 5, "vector": [0, 0, 5],
        "direction": "two-distances", "distance2": 3, "operation": "new"}}
    ok, bodies = built(rebuild([feature]))
    assert ok
    assert abs(bodies[0]["volume"] - 800.0) < 1e-4, bodies[0]["volume"]


def test_symmetric_revolve_spans_both_sides_of_profile_plane():
    def revolve(symmetric):
        feature = {"id": "r", "type": "revolve", "params": {
            "profile": RECT, "angle": 90, "axisStart": [0, 0, 0],
            "axisEnd": [0, 1, 0], "symmetric": symmetric, "operation": "new"}}
        ok, bodies = built(rebuild([feature]))
        assert ok
        return bodies[0]

    normal = revolve(False)
    symmetric = revolve(True)
    assert abs(normal["volume"] - symmetric["volume"]) < 1e-3
    def vertices(body):
        return body["mesh"]["vertices"]
    zs_normal = [point[2] for point in vertices(normal)]
    zs_symmetric = [point[2] for point in vertices(symmetric)]
    assert max(zs_normal) <= 1e-6
    assert min(zs_symmetric) < -1.0 < 1.0 < max(zs_symmetric)  # centred across Z=0


def test_chamfer_distance_angle_builds_real_solid():
    first = rebuild([BOX])
    assert built(first)[0]
    reference = {"id": first["bodies"][0]["edgeIds"][0]}
    chamfer = {"id": "c", "type": "chamfer", "params": {
        "distance": 1, "angle": 45, "mode": "distance-angle", "edges": [reference]}}
    ok, bodies = built(rebuild([BOX, chamfer]))
    assert ok
    assert 990.0 < bodies[0]["volume"] < 1000.0

    # distance-distance with an explicit second offset stays supported.
    chamfer2 = {"id": "c2", "type": "chamfer", "params": {
        "distance": 1, "distance2": 2, "edges": [reference]}}
    ok, bodies = built(rebuild([BOX, chamfer2]))
    assert ok
    assert abs(bodies[0]["volume"] - 990.0) < 1e-3
