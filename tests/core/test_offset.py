"""Core sketch offset (Sprint 1, section 3.5)."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.sketch import offset_circle, offset_line, offset_polyline


def test_offset_line_signed_parallel() -> None:
    assert offset_line([0, 0], [10, 0], 1) == ((0.0, 1.0), (10.0, 1.0))
    assert offset_line([0, 0], [10, 0], -1) == ((0.0, -1.0), (10.0, -1.0))
    # perpendicular orientation
    a, b = offset_line([0, 0], [0, 10], 2)
    assert a == (-2.0, 0.0) and b == (-2.0, 10.0)


def test_offset_line_rejects_zero_length_and_bad_input() -> None:
    with pytest.raises(ValidationError):
        offset_line([1, 1], [1, 1], 1)
    with pytest.raises(ValidationError):
        offset_line([0, 0], [1, 0], float("inf"))
    with pytest.raises(ValidationError):
        offset_line([0, 0], ["x", 0], 1)


def test_offset_circle_concentric_radius() -> None:
    center, r = offset_circle([3, 4], 5, 1)
    assert center == (3.0, 4.0) and r == 6.0
    assert offset_circle([0, 0], 5, -2)[1] == 3.0


def test_offset_circle_rejects_nonpositive_result() -> None:
    with pytest.raises(ValidationError):
        offset_circle([0, 0], 5, -5)      # radius -> 0
    with pytest.raises(ValidationError):
        offset_circle([0, 0], 5, -10)     # radius -> negative
    with pytest.raises(ValidationError):
        offset_circle([0, 0], 0, 1)       # non-positive input radius


def test_offset_polyline_closed_square_miter() -> None:
    sq = [[0, 0], [10, 0], [10, 10], [0, 10]]
    out = offset_polyline(sq, -1)          # outward (CCW)
    assert out == [(-1.0, -1.0), (11.0, -1.0), (11.0, 11.0), (-1.0, 11.0)]
    inward = offset_polyline(sq, 1)
    assert inward == [(1.0, 1.0), (9.0, 1.0), (9.0, 9.0), (1.0, 9.0)]


def test_offset_polyline_drops_repeated_closing_vertex() -> None:
    sq = [[0, 0], [10, 0], [10, 10], [0, 10], [0, 0]]
    assert offset_polyline(sq, -1) == [(-1.0, -1.0), (11.0, -1.0), (11.0, 11.0), (-1.0, 11.0)]


def test_offset_polyline_rejects_open_and_too_few() -> None:
    with pytest.raises(ValidationError):
        offset_polyline([[0, 0], [10, 0], [10, 10]], 1, closed=False)
    with pytest.raises(ValidationError):
        offset_polyline([[0, 0], [10, 0]], 1)


def test_offset_does_not_mutate_input() -> None:
    sq = [[0, 0], [10, 0], [10, 10], [0, 10]]
    snapshot = [list(p) for p in sq]
    offset_polyline(sq, 1)
    assert sq == snapshot
