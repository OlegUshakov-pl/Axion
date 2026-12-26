"""Core sketch extend (Sprint 1, section 3.5)."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.sketch import extend_line, extend_line_to_point


def test_extend_end_to_point_projects_onto_line() -> None:
    a, b = extend_line_to_point((0, 0), (10, 0), (15, 5), side="end")
    assert a == (0.0, 0.0) and b == (15.0, 0.0)


def test_extend_start_to_point() -> None:
    a, b = extend_line_to_point((0, 0), (10, 0), (-4, 3), side="start")
    assert a == (-4.0, 0.0) and b == (10.0, 0.0)


def test_extend_to_point_rejects_shortening() -> None:
    with pytest.raises(ValidationError):
        extend_line_to_point((0, 0), (10, 0), (5, 0), side="end")   # inside
    with pytest.raises(ValidationError):
        extend_line_to_point((0, 0), (10, 0), (5, 0), side="start")
    with pytest.raises(ValidationError):
        extend_line_to_point((0, 0), (10, 0), (15, 0), side="nope")


def test_extend_to_straight_cutter() -> None:
    # vertical cutter at x=15; extend end to it
    a, b = extend_line((0, 0), (10, 0), [((15, -1), (15, 1))], side="end")
    assert a == (0.0, 0.0) and b == (15.0, 0.0)


def test_extend_start_to_cutter() -> None:
    a, b = extend_line((0, 0), (10, 0), [((-3, -1), (-3, 1))], side="start")
    assert a == (-3.0, 0.0) and b == (10.0, 0.0)


def test_extend_both_sides() -> None:
    a, b = extend_line((0, 0), (10, 0), [((-3, -1), (-3, 1)), ((15, -1), (15, 1))], side="both")
    assert a == (-3.0, 0.0) and b == (15.0, 0.0)


def test_extend_no_boundary_keeps_segment() -> None:
    a, b = extend_line((0, 0), (10, 0), [((100, 100), (100, 200))], side="end")
    assert a == (0.0, 0.0) and b == (10.0, 0.0)


def test_extend_picks_nearest_boundary() -> None:
    cutters = [((20, -1), (20, 1)), ((15, -1), (15, 1))]
    a, b = extend_line((0, 0), (10, 0), cutters, side="end")
    assert b == (15.0, 0.0)   # nearest


def test_extend_rejects_bad_side_and_cutter() -> None:
    with pytest.raises(ValidationError):
        extend_line((0, 0), (10, 0), [], side="nope")
    with pytest.raises(ValidationError):
        extend_line((0, 0), (10, 0), [((1, 1),)])   # not a pair
