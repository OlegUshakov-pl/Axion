"""Core sketch split / trim (Sprint 1, section 3.5)."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.sketch.trim import (
    split_line,
    split_line_at_point,
    trim_line,
    trim_line_by_cutters,
)


def test_split_line_at_parameter() -> None:
    left, right = split_line((0, 0), (10, 0), 0.25)
    assert left == ((0.0, 0.0), (2.5, 0.0))
    assert right == ((2.5, 0.0), (10.0, 0.0))


def test_split_line_rejects_bad_parameter_and_degenerate() -> None:
    with pytest.raises(ValidationError):
        split_line((0, 0), (10, 0), 0.0)
    with pytest.raises(ValidationError):
        split_line((0, 0), (10, 0), 1.0)
    with pytest.raises(ValidationError):
        split_line((0, 0), (10, 0), 1.5)
    with pytest.raises(ValidationError):
        split_line((1, 1), (1, 1), 0.5)


def test_split_line_at_point_projects() -> None:
    left, right = split_line_at_point((0, 0), (10, 0), (3, 5))   # projects to (3,0)
    assert left[1] == (3.0, 0.0) and right[0] == (3.0, 0.0)
    with pytest.raises(ValidationError):
        split_line_at_point((0, 0), (10, 0), (-1, 0))            # outside segment


def test_trim_line_removes_middle_span() -> None:
    outer = trim_line((0, 0), (10, 0), 0.2, 0.8)
    assert outer == [((0.0, 0.0), (2.0, 0.0)), ((8.0, 0.0), (10.0, 0.0))]
    assert trim_line((0, 0), (10, 0), 0.2, 0.8, keep="left") == [((0.0, 0.0), (2.0, 0.0))]
    assert trim_line((0, 0), (10, 0), 0.2, 0.8, keep="right") == [((8.0, 0.0), (10.0, 0.0))]


def test_trim_line_edge_spans() -> None:
    # trimming from an endpoint keeps a single outer piece
    assert trim_line((0, 0), (10, 0), 0.0, 0.5) == [((5.0, 0.0), (10.0, 0.0))]
    assert trim_line((0, 0), (10, 0), 0.5, 1.0) == [((0.0, 0.0), (5.0, 0.0))]
    # trimming whole segment removes everything
    assert trim_line((0, 0), (10, 0), 0.0, 1.0) == []


def test_trim_line_rejects_bad_span_and_keep() -> None:
    with pytest.raises(ValidationError):
        trim_line((0, 0), (10, 0), 0.8, 0.2, keep="outer")   # t0 < t1 required
    with pytest.raises(ValidationError):
        trim_line((0, 0), (10, 0), 0.5, 0.5)                 # t0<t1 required
    with pytest.raises(ValidationError):
        trim_line((0, 0), (10, 0), 0.2, 0.8, keep="nope")


def test_trim_line_by_cutters_keeps_piece_at_keep_at() -> None:
    cutters = [((4, -1), (4, 1)), ((7, -1), (7, 1))]
    kept_left = trim_line_by_cutters((0, 0), (10, 0), cutters, keep_at=0.1)
    assert kept_left == [((0.0, 0.0), (4.0, 0.0))]
    kept_mid = trim_line_by_cutters((0, 0), (10, 0), cutters, keep_at=0.5)
    assert kept_mid == [((4.0, 0.0), (7.0, 0.0))]
    kept_right = trim_line_by_cutters((0, 0), (10, 0), cutters, keep_at=0.9)
    assert kept_right == [((7.0, 0.0), (10.0, 0.0))]


def test_split_polyline_at_cutters() -> None:
    from axion.core.sketch import split_polyline_at_cutters
    open_pieces = split_polyline_at_cutters([[0, 0], [2, 0], [2, 1]], [((1, -1), (1, 1))], closed=False)
    assert len(open_pieces) == 2 and open_pieces[0][-1] == (1.0, 0.0) and open_pieces[1][0] == (1.0, 0.0)
    closed_pieces = split_polyline_at_cutters([[0, 0], [4, 0], [4, 4], [0, 4]], [((2, -1), (2, 1))], closed=True)
    assert len(closed_pieces) == 2


def test_trim_line_by_cutters_rejects_bad_cutter() -> None:
    with pytest.raises(ValidationError):
        trim_line_by_cutters((0, 0), (10, 0), [((4, -1),)])   # not a pair
