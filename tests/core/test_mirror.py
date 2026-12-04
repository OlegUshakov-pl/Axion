"""Core sketch mirror (Sprint 1, section 3.5)."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.sketch import mirror_entity, mirror_point, mirror_point_about_point

# mirror axis: y-axis (x=0)
Y_AXIS = (((0, -1), (0, 1)))


def test_mirror_point_across_vertical_axis() -> None:
    assert mirror_point((3, 5), (0, 0), (0, 1)) == (-3.0, 5.0)


def test_mirror_point_across_arbitrary_line() -> None:
    # line y = x; reflect (1,0) -> (0,1)
    assert mirror_point((1, 0), (0, 0), (1, 1)) == (0.0, 1.0)


def test_mirror_point_about_point() -> None:
    assert mirror_point_about_point((1, 2), (0, 0)) == (-1.0, -2.0)
    assert mirror_point_about_point((3, 4), (1, 1)) == (-1.0, -2.0)


def test_degenerate_mirror_axis_rejected() -> None:
    with pytest.raises(ValidationError):
        mirror_point((1, 0), (0, 0), (0, 0))


def test_mirror_line_entity() -> None:
    ent = {"id": "l", "type": "LINE", "points": [[3, 0], [3, 4]]}
    out = mirror_entity(ent, (0, 0), (0, 1))
    assert out["points"] == [[-3.0, 0.0], [-3.0, 4.0]]
    assert out["type"] == "LINE" and out["id"] == "l"
    assert ent["points"] == [[3, 0], [3, 4]]          # input not mutated


def test_mirror_polyline_entity() -> None:
    ent = {"id": "p", "type": "POLYLINE", "closed": True, "points": [[1, 0], [2, 0], [2, 1]]}
    out = mirror_entity(ent, (0, 0), (0, 1))
    assert out["points"] == [[-1.0, 0.0], [-2.0, 0.0], [-2.0, 1.0]]
    assert out["closed"] is True


def test_mirror_circle_entity_center_only() -> None:
    ent = {"id": "c", "type": "CIRCLE", "center": [3, 4], "radius": 2}
    out = mirror_entity(ent, (0, 0), (0, 1))
    assert out["center"] == [-3.0, 4.0] and out["radius"] == 2


def test_mirror_preserves_construction_flag() -> None:
    ent = {"id": "l", "type": "LINE", "points": [[1, 0], [1, 1]], "construction": True}
    assert mirror_entity(ent, (0, 0), (0, 1))["construction"] is True


def test_mirror_unsupported_type_rejected() -> None:
    with pytest.raises(ValidationError):
        mirror_entity({"id": "a", "type": "ARC", "center": [0, 0], "radius": 1}, (0, 0), (0, 1))
