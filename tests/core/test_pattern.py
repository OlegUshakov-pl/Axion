"""Core sketch pattern (Sprint 1, section 3.5)."""
from __future__ import annotations

import math

import pytest

from axion.core import ValidationError
from axion.core.sketch import pattern_circular, pattern_linear


def test_pattern_linear() -> None:
    ent = {"id": "l", "type": "LINE", "points": [[0, 0], [1, 0]]}
    out = pattern_linear(ent, 2, 0, 3)
    assert len(out) == 3
    assert out[0]["points"] == [[0, 0], [1, 0]]                 # original
    assert out[1]["points"] == [[2, 0], [3, 0]]
    assert out[2]["points"] == [[4, 0], [5, 0]]
    assert ent["points"] == [[0, 0], [1, 0]]                    # not mutated


def test_pattern_linear_circle_and_count_one() -> None:
    c = {"id": "c", "type": "CIRCLE", "center": [0, 0], "radius": 1}
    assert pattern_linear(c, 1, 1, 1) == [c]
    out = pattern_linear(c, 1, 1, 2)
    assert out[1]["center"] == [1, 1]


def test_pattern_linear_rejects_bad_count() -> None:
    ent = {"id": "l", "type": "LINE", "points": [[0, 0], [1, 0]]}
    with pytest.raises(ValidationError):
        pattern_linear(ent, 1, 0, 0)
    with pytest.raises(ValidationError):
        pattern_linear(ent, 1, 0, 1.5)  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        pattern_linear(ent, 1, 0, -1)


def test_pattern_circular_full_turn_no_duplicate_seam() -> None:
    ent = {"id": "p", "type": "POINT", "position": [1, 0]}
    out = pattern_circular(ent, (0, 0), 4, 360)
    assert len(out) == 4
    # original + 90/180/270; nothing duplicated back at start
    pts = [tuple(o["position"]) for o in out]
    assert pts[0] == (1.0, 0.0)
    assert (round(pts[1][0], 6), round(pts[1][1], 6)) == (0.0, 1.0)
    assert (round(pts[2][0], 6), round(pts[2][1], 6)) == (-1.0, 0.0)
    assert (round(pts[3][0], 6), round(pts[3][1], 6)) == (0.0, -1.0)


def test_pattern_circular_partial_angle_inclusive() -> None:
    ent = {"id": "p", "type": "POINT", "position": [1, 0]}
    out = pattern_circular(ent, (0, 0), 3, 180)   # 0, 90, 180
    assert (round(out[2]["position"][0], 6), round(out[2]["position"][1], 6)) == (-1.0, 0.0)


def test_pattern_circular_radius_preserved() -> None:
    ent = {"id": "c", "type": "CIRCLE", "center": [1, 0], "radius": 2}
    out = pattern_circular(ent, (0, 0), 4, 360)
    for o in out:
        cx, cy = o["center"]
        assert math.hypot(cx, cy) == pytest.approx(1.0) and o["radius"] == 2
