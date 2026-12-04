"""Core sketch profile validation (Sprint 1, section 3.4)."""
from __future__ import annotations

import copy

import pytest

from axion.core import ValidationError
from axion.core.sketch import validate_profile


def rect_lines() -> list[dict]:
    return [
        {"id": "l1", "type": "LINE", "points": [[0, 0], [10, 0]]},
        {"id": "l2", "type": "LINE", "points": [[10, 0], [10, 10]]},
        {"id": "l3", "type": "LINE", "points": [[10, 10], [0, 10]]},
        {"id": "l4", "type": "LINE", "points": [[0, 10], [0, 0]]},
    ]


def test_closed_rectangle_from_four_lines_is_ok() -> None:
    result = validate_profile(rect_lines())
    assert result.ok and result.loops_count == 1 and result.errors == []
    assert result.to_dict()["ok"] is True


def test_closed_polyline_is_ok() -> None:
    poly = {"id": "p", "type": "POLYLINE", "closed": True,
            "points": [[0, 0], [10, 0], [10, 10], [0, 10]]}
    result = validate_profile([poly])
    assert result.ok and result.loops_count == 1
    assert result.loops[0].kind == "closed-polyline"


def test_standalone_circle_is_ok() -> None:
    result = validate_profile([{"id": "c", "type": "CIRCLE", "center": [5, 5], "radius": 3}])
    assert result.ok and result.loops_count == 1 and result.loops[0].kind == "circle"


def test_construction_geometry_is_not_profile() -> None:
    extra = {"id": "cx", "type": "LINE", "points": [[0, 0], [5, 5]], "construction": True}
    assert validate_profile(rect_lines() + [extra]).ok


def test_open_profile_blocked_with_gap_location_and_nearest_endpoint() -> None:
    open_three = rect_lines()[:3]  # missing 4th side (0,10)->(0,0)
    result = validate_profile(open_three)
    assert not result.ok and result.loops_count == 0
    not_closed = [e for e in result.errors if e.code == "not-closed"]
    assert not_closed
    for err in not_closed:
        assert err.message.startswith("Profile not closed at (")
        assert err.location is not None
    # The two dangling endpoints are the gap; each points to the other.
    locations = {err.location for err in not_closed}
    assert (0.0, 0.0) in locations and (0.0, 10.0) in locations
    pairs = {(err.location, err.nearest) for err in not_closed}
    assert ((0.0, 0.0), (0.0, 10.0)) in pairs
    assert ((0.0, 10.0), (0.0, 0.0)) in pairs


def test_open_polyline_is_not_closed() -> None:
    poly = {"id": "p", "type": "POLYLINE", "closed": False, "points": [[0, 0], [10, 0], [10, 10]]}
    result = validate_profile([poly])
    assert not result.ok and any(e.code == "not-closed" for e in result.errors)


def test_self_intersection_detected_with_location() -> None:
    bowtie = {"id": "b", "type": "POLYLINE", "closed": True,
              "points": [[0, 0], [1, 1], [0, 1], [1, 0]]}
    result = validate_profile([bowtie])
    assert not result.ok
    hits = [e for e in result.errors if e.code == "self-intersection"]
    assert hits and hits[0].message == "Self-intersection at (0.5, 0.5)."
    assert hits[0].location == (0.5, 0.5)


def test_dangling_endpoint_reported_when_closed_loop_present() -> None:
    extra = {"id": "spur", "type": "LINE", "points": [[20, 20], [25, 25]]}
    result = validate_profile(rect_lines() + [extra])
    assert not result.ok
    assert any(e.code == "dangling" for e in result.errors)
    assert result.loops_count == 1  # the rectangle is still a closed loop


def test_duplicate_edge_reported() -> None:
    dup = rect_lines() + [{"id": "l1b", "type": "LINE", "points": [[10, 0], [0, 0]]}]
    result = validate_profile(dup)
    assert not result.ok and any(e.code == "duplicate" for e in result.errors)


def test_duplicate_entity_id_reported() -> None:
    dup = rect_lines() + [{"id": "l1", "type": "LINE", "points": [[100, 100], [200, 100]]}]
    result = validate_profile(dup)
    assert not result.ok and any(e.code == "duplicate" for e in result.errors)


def test_degenerate_zero_length_edge_reported() -> None:
    extra = {"id": "z", "type": "LINE", "points": [[3, 3], [3, 3]]}
    result = validate_profile(rect_lines() + [extra])
    assert not result.ok and any(e.code == "degenerate" for e in result.errors)


def test_multiple_loops_allowed_for_extrude_rejected_for_revolve() -> None:
    outer = {"id": "outer", "type": "POLYLINE", "closed": True,
             "points": [[0, 0], [10, 0], [10, 10], [0, 10]]}
    inner = {"id": "inner", "type": "POLYLINE", "closed": True,
             "points": [[2, 2], [4, 2], [4, 4], [2, 4]]}
    assert validate_profile([outer, inner], allow_multiple=True).ok
    rejected = validate_profile([outer, inner], allow_multiple=False)
    assert not rejected.ok and any(e.code == "multiple-loops" for e in rejected.errors)


def test_empty_profile_is_not_ok() -> None:
    result = validate_profile([])
    assert not result.ok and any(e.code == "empty" for e in result.errors)


def test_does_not_mutate_input() -> None:
    entities = rect_lines()
    snapshot = copy.deepcopy(entities)
    validate_profile(entities)
    assert entities == snapshot


def test_unsupported_entity_type_fails_visibly() -> None:
    with pytest.raises(ValidationError):
        validate_profile([{"id": "a", "type": "ARC", "center": [0, 0], "radius": 1}])


def test_malformed_point_fails_visibly() -> None:
    with pytest.raises(ValidationError):
        validate_profile([{"id": "l", "type": "LINE", "points": [[0, 0], ["x", 1]]}])


def test_nonpositive_radius_rejected() -> None:
    with pytest.raises(ValidationError):
        validate_profile([{"id": "c", "type": "CIRCLE", "center": [0, 0], "radius": 0}])


def test_invalid_tolerance_rejected() -> None:
    with pytest.raises(ValidationError):
        validate_profile(rect_lines(), tol=0)


def test_not_a_list_rejected() -> None:
    with pytest.raises(ValidationError):
        validate_profile({"type": "LINE"})  # type: ignore[arg-type]
