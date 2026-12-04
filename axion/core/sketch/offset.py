"""Sketch offset (Sprint 1, section 3.5).

Offset straight + circular geometry. This is a *core*, kernel-independent
helper; it does not silently clean up self-intersections from oversized
offsets. Scope (explicit):

- :func:`offset_line` -> a parallel line at signed distance.
- :func:`offset_circle` -> concentric circle, radius + distance.
- :func:`offset_polyline` -> closed polyline offset with miter joins. Corners
  are intersected; no self-intersection removal / round / chamfer joins, no
  open-polyline offset (use :func:`offset_line` per edge). Oversized offsets
  may self-intersect; that is reported by profile validation, not here.

Not implemented here (tracked separately): trim / extend / split / sketch
fillet / sketch chamfer / sketch pattern / sketch mirror, construction toggle,
projected geometry, sketch-on-face.
"""
from __future__ import annotations

import math

from axion.core.errors import ValidationError

Point = tuple[float, float]

_EPS = 1e-12


def _p(value: object) -> Point:
    try:
        x = float(value[0]); y = float(value[1])  # type: ignore[index]
    except (TypeError, ValueError, IndexError, KeyError) as error:
        raise ValidationError("Point must be [x, y].") from error
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValidationError("Point must contain finite numbers.")
    return (x, y)


def _dist_check(distance: object) -> float:
    try:
        d = float(distance)  # type: ignore[arg-type]
    except (TypeError, ValueError) as error:
        raise ValidationError("Offset distance must be a number.") from error
    if not math.isfinite(d):
        raise ValidationError("Offset distance must be finite.")
    return d


def _offset_line_points(a: Point, b: Point, distance: float) -> tuple[Point, Point]:
    dx = b[0] - a[0]; dy = b[1] - a[1]
    length = math.hypot(dx, dy)
    if length <= _EPS:
        raise ValidationError("Cannot offset a zero-length line.")
    # Unit normal (left of a->b); signed distance picks side.
    nx = -dy / length * distance
    ny = dx / length * distance
    return ((a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny))


def offset_line(a: object, b: object, distance: object) -> tuple[Point, Point]:
    """Parallel line offset; returns new ``(a, b)``."""
    pa, pb = _p(a), _p(b)
    return _offset_line_points(pa, pb, _dist_check(distance))


def offset_circle(center: object, radius: object, distance: object) -> tuple[Point, float]:
    """Concentric circle; ``radius + distance``. Rejects non-positive result."""
    c = _p(center)
    try:
        r = float(radius)  # type: ignore[arg-type]
    except (TypeError, ValueError) as error:
        raise ValidationError("Radius must be a number.") from error
    if not math.isfinite(r) or r <= 0:
        raise ValidationError("Radius must be a positive finite number.")
    new_r = r + _dist_check(distance)
    if new_r <= _EPS:
        raise ValidationError("Offset would produce a non-positive radius.")
    return (c, new_r)


def _line_intersection(a1: Point, a2: Point, b1: Point, b2: Point) -> Point | None:
    d1x = a2[0] - a1[0]; d1y = a2[1] - a1[1]
    d2x = b2[0] - b1[0]; d2y = b2[1] - b1[1]
    denom = d1x * d2y - d1y * d2x
    if abs(denom) <= _EPS:
        return None
    t = ((b1[0] - a1[0]) * d2y - (b1[1] - a1[1]) * d2x) / denom
    return (a1[0] + t * d1x, a1[1] + t * d1y)


def offset_polyline(points: object, distance: object, *, closed: bool = True) -> list[Point]:
    """Offset a polyline. Only ``closed=True`` (miter) is supported here."""
    if not closed:
        raise ValidationError("offset_polyline supports closed polylines only; offset open edges with offset_line.")
    if not isinstance(points, (list, tuple)) or len(points) < 3:
        raise ValidationError("Closed polyline needs at least three points.")
    d = _dist_check(distance)
    pts = [_p(p) for p in points]
    n = len(pts)
    # Drop a repeated closing vertex if present.
    if pts[0] == pts[-1]:
        pts = pts[:-1]
        n = len(pts)
        if n < 3:
            raise ValidationError("Closed polyline needs at least three distinct points.")

    # Offset each edge; remember infinite offset lines for corner intersection.
    offset_edges: list[tuple[Point, Point]] = []
    for i in range(n):
        a = pts[i]; b = pts[(i + 1) % n]
        offset_edges.append(_offset_line_points(a, b, d))

    out: list[Point] = []
    for i in range(n):
        prev = offset_edges[(i - 1) % n]   # edge ending at vertex i
        curr = offset_edges[i]             # edge starting at vertex i
        hit = _line_intersection(prev[0], prev[1], curr[0], curr[1])
        out.append(hit if hit is not None else curr[0])
    return out
