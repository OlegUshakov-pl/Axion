"""Core sketch fillet + chamfer (Sprint 1, section 3.5)."""
from __future__ import annotations

import math

import pytest

from axion.core import ValidationError
from axion.core.sketch import chamfer_corner, fillet_corner


def test_chamfer_corner_right_angle() -> None:
    # corner at origin; l1 -> (-10,0), l2 -> (0,10); chamfer distance 2
    out = chamfer_corner((-10, 0), (0, 0), (0, 10), 2)
    assert out["l1"] == ((-10.0, 0.0), (-2.0, 0.0))
    assert out["l2"] == ((0.0, 2.0), (0.0, 10.0))
    assert out["chamfer"] == ((-2.0, 0.0), (0.0, 2.0))


def test_chamfer_rejects_too_large() -> None:
    with pytest.raises(ValidationError):
        chamfer_corner((-10, 0), (0, 0), (0, 10), 100)
    with pytest.raises(ValidationError):
        chamfer_corner((-10, 0), (0, 0), (0, 10), 0)
    with pytest.raises(ValidationError):
        chamfer_corner((-10, 0), (0, 0), (0, 10), -1)


def test_fillet_corner_right_angle() -> None:
    r = 2.0
    out = fillet_corner((-10, 0), (0, 0), (0, 10), r)
    arc = out["arc"]
    # tangent length == r for 90deg corner; trimmed lines shortened by r
    assert out["l1"][1][0] == pytest.approx(-r) and out["l1"][1][1] == pytest.approx(0.0)
    assert out["l2"][0][0] == pytest.approx(0.0) and out["l2"][0][1] == pytest.approx(r)
    assert arc["radius"] == r
    # tangent points are `r` away from the corner
    assert math.hypot(*arc["start"]) == pytest.approx(r)
    assert math.hypot(*arc["end"]) == pytest.approx(r)
    # center inside the corner, `r` from both tangent points
    c = arc["center"]
    assert math.hypot(arc["start"][0] - c[0], arc["start"][1] - c[1]) == pytest.approx(r)
    assert math.hypot(arc["end"][0] - c[0], arc["end"][1] - c[1]) == pytest.approx(r)
    # sweep from start to end is counter-clockwise
    assert arc["clockwise"] is False


def test_fillet_corner_other_orientation() -> None:
    # l2 goes downward: interior is the lower-left quadrant
    r = 2.0
    out = fillet_corner((-10, 0), (0, 0), (0, -10), r)
    arc = out["arc"]
    c = arc["center"]
    assert c[0] == pytest.approx(-r) and c[1] == pytest.approx(-r)
    assert math.hypot(arc["start"][0] - c[0], arc["start"][1] - c[1]) == pytest.approx(r)
    assert math.hypot(arc["end"][0] - c[0], arc["end"][1] - c[1]) == pytest.approx(r)
    # sweep from start to end is clockwise
    assert arc["clockwise"] is True


def test_fillet_rejects_straight_and_too_large() -> None:
    with pytest.raises(ValidationError):
        fillet_corner((-10, 0), (0, 0), (10, 0), 1)     # straight (180deg)
    with pytest.raises(ValidationError):
        fillet_corner((-10, 0), (0, 0), (0, 10), 1000)  # radius too large
    with pytest.raises(ValidationError):
        fillet_corner((-10, 0), (0, 0), (0, 10), 0)
