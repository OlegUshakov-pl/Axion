"""Sketch extend (Sprint 1, section 3.5).

Extend a straight segment to reach a boundary. Inverse of trim. Core,
kernel-independent. Scope (explicit): straight ``LINE`` segments extended to
straight ``cutters`` or to a target point; ``side`` picks which end to extend.
No boundary auto-detection, no extend for POLYLINE/CIRCLE/ARC/SPLINE (kernel /
JS handle richer cases), no profile re-validation here.
"""
from __future__ import annotations

import math

from axion.core.errors import ValidationError

Point = tuple[float, float]
_EPS = 1e-9

SIDE_START = "start"
SIDE_END = "end"
SIDE_BOTH = "both"


def _p(value: object) -> Point:
    try:
        x = float(value[0]); y = float(value[1])  # type: ignore[index]
    except (TypeError, ValueError, IndexError, KeyError) as error:
        raise ValidationError("Point must be [x, y].") from error
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValidationError("Point must contain finite numbers.")
    return (x, y)


def _unit(a: Point, b: Point) -> Point:
    dx = b[0] - a[0]; dy = b[1] - a[1]
    length = math.hypot(dx, dy)
    if length <= _EPS:
        raise ValidationError("Cannot extend a zero-length segment.")
    return (dx / length, dy / length)


def _project_t(a: Point, b: Point, point: Point) -> float:
    dx = b[0] - a[0]; dy = b[1] - a[1]
    length2 = dx * dx + dy * dy
    if length2 <= _EPS:
        raise ValidationError("Cannot extend a zero-length segment.")
    return ((point[0] - a[0]) * dx + (point[1] - a[1]) * dy) / length2


def extend_line_to_point(a: object, b: object, point: object, side: str = SIDE_END) -> tuple[Point, Point]:
    """Extend ``a->b`` so that ``side`` reaches ``point`` (projected onto line).

    Only extends (never shortens): for ``side='end'`` the new end is the
    projection of ``point`` onto the line at parameter ``t >= 1``; for
    ``side='start'`` ``t <= 0``. Points inside the segment are rejected.
    """
    pa, pb, pp = _p(a), _p(b), _p(point)
    _check_side(side)
    t = _project_t(pa, pb, pp)
    if side == SIDE_END:
        if t < 1.0 - _EPS:
            raise ValidationError("Point does not extend the end; projection is inside the segment.")
        dx = pb[0] - pa[0]; dy = pb[1] - pa[1]
        return (pa, (pa[0] + dx * t, pa[1] + dy * t))
    if side == SIDE_START:
        if t > _EPS:
            raise ValidationError("Point does not extend the start; projection is inside the segment.")
        dx = pb[0] - pa[0]; dy = pb[1] - pa[1]
        return ((pa[0] + dx * t, pa[1] + dy * t), pb)
    raise ValidationError("extend_line_to_point supports side 'start' or 'end'.")


def extend_line(a: object, b: object, cutters: list, side: str = SIDE_END) -> tuple[Point, Point]:
    """Extend ``a->b`` to the nearest straight ``cutter`` intersection on ``side``.

    ``cutters`` are ``(c0, c1)`` segment pairs. For ``side='end'`` extends the
    end forward to the nearest intersection with parameter ``t > 1``; for
    ``side='start'`` extends the start backward to nearest ``t < 0``; for
    ``side='both'`` does both. Nothing happens on a side with no boundary.
    """
    pa, pb = _p(a), _p(b)
    _check_side(side)
    ux, uy = _unit(pa, pb)

    best_end: float | None = None   # t > 1
    best_start: float | None = None  # t < 0
    for cutter in cutters or []:
        try:
            c0 = _p(cutter[0]); c1 = _p(cutter[1])
        except (ValidationError, IndexError, TypeError, KeyError):
            raise ValidationError("Cutter must be a (point, point) pair.") from None
        hit = _intersect_line_with_segment(pa, ux, uy, c0, c1)
        if hit is None:
            continue
        t = _project_t(pa, pb, hit)
        if t > 1.0 + _EPS and (best_end is None or t < best_end):
            best_end = t
        if t < -_EPS and (best_start is None or t > best_start):
            best_start = t

    out_a, out_b = pa, pb
    if side in (SIDE_START, SIDE_BOTH) and best_start is not None:
        out_a = (pa[0] + (pb[0] - pa[0]) * best_start, pa[1] + (pb[1] - pa[1]) * best_start)
    if side in (SIDE_END, SIDE_BOTH) and best_end is not None:
        out_b = (pa[0] + (pb[0] - pa[0]) * best_end, pa[1] + (pb[1] - pa[1]) * best_end)
    return (out_a, out_b)


def _intersect_line_with_segment(origin: Point, ux: float, uy: float, c0: Point, c1: Point) -> Point | None:
    """Intersection of infinite line ``origin + t*(ux,uy)`` with segment ``c0->c1``."""
    sdx = c1[0] - c0[0]; sdy = c1[1] - c0[1]
    denom = ux * sdy - uy * sdx
    if abs(denom) <= _EPS:
        return None  # parallel
    # solve origin + t*u = c0 + s*sd
    rx = c0[0] - origin[0]; ry = c0[1] - origin[1]
    t = (rx * sdy - ry * sdx) / denom
    s = (rx * uy - ry * ux) / denom
    if -_EPS <= s <= 1.0 + _EPS:
        return (origin[0] + t * ux, origin[1] + t * uy)
    return None


def _check_side(side: str) -> None:
    if side not in (SIDE_START, SIDE_END, SIDE_BOTH):
        raise ValidationError(f"Unknown extend side: {side!r}.")
