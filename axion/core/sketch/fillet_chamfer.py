"""Sketch fillet + chamfer (Sprint 1, section 3.5).

Round / bevel a corner between two straight segments. Core, kernel-independent.
Scope (explicit): a single corner ``P`` shared by two straight segments
``l1 = (a, P)`` and ``l2 = (P, b)``.

- :func:`chamfer_corner` -> trim both segments back by ``distance`` and connect.
  (Chamfer distance-distance; distance-angle is not implemented here.)
- :func:`fillet_corner` -> trim both segments back by the tangent length and
  insert a tangent arc of ``radius``. Returns trimmed lines + arc geometry;
  no rollback-on-failure at the kernel level here (caller validates profile).

Not implemented here: multi-edge fillet, curve fillet, variable radius,
feature-level (solid) fillet/chamfer (Sprint 2), pattern, trim interactions.
"""
from __future__ import annotations

import math

from axion.core.errors import ValidationError

Point = tuple[float, float]
_EPS = 1e-9


def _p(value: object) -> Point:
    try:
        x = float(value[0]); y = float(value[1])  # type: ignore[index]
    except (TypeError, ValueError, IndexError, KeyError) as error:
        raise ValidationError("Point must be [x, y].") from error
    if not (math.isfinite(x) and math.isfinite(y)):
        raise ValidationError("Point must contain finite numbers.")
    return (x, y)


def _sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def _unit(a: Point, b: Point) -> Point:
    dx = b[0] - a[0]; dy = b[1] - a[1]
    length = math.hypot(dx, dy)
    if length <= _EPS:
        raise ValidationError("Corner segment is zero-length.")
    return (dx / length, dy / length)


def _check_dist(distance: object, name: str) -> float:
    try:
        d = float(distance)  # type: ignore[arg-type]
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{name} must be a number.") from error
    if not math.isfinite(d) or d <= 0:
        raise ValidationError(f"{name} must be a positive finite number.")
    return d


def chamfer_corner(a: object, corner: object, b: object, distance: object) -> dict:
    """Bevel a shared corner: trim both segments by ``distance``, connect.

    ``l1 = (a, corner)``, ``l2 = (corner, b)``. Returns trimmed ``l1``/``l2``
    and the chamfer ``chamfer`` segment. Requires ``distance`` shorter than
    both incident segments.
    """
    pa, p, pb = _p(a), _p(corner), _p(b)
    d = _check_dist(distance, "distance")
    d1 = _unit(pa, p)          # direction into corner along l1
    d2 = _unit(p, pb)          # direction out of corner along l2
    len1 = math.hypot(*_sub(p, pa)); len2 = math.hypot(*_sub(pb, p))
    if d >= len1 - _EPS or d >= len2 - _EPS:
        raise ValidationError("Chamfer distance exceeds an incident segment.")
    trim1 = (p[0] - d1[0] * d, p[1] - d1[1] * d)   # pull back along l1
    trim2 = (p[0] + d2[0] * d, p[1] + d2[1] * d)   # push forward along l2
    return {
        "l1": (pa, trim1),
        "l2": (trim2, pb),
        "chamfer": (trim1, trim2),
    }


def fillet_corner(a: object, corner: object, b: object, radius: object) -> dict:
    """Round a shared corner with a tangent arc of ``radius``.

    Returns trimmed ``l1``/``l2`` + ``arc`` (center, radius, start/end tangent
    points, start/end angles, and whether it is clockwise). Requires the
    tangent length to fit within both incident segments; otherwise
    ``ValidationError`` (kernel rolls back on failure; not handled here).
    """
    pa, p, pb = _p(a), _p(corner), _p(b)
    r = _check_dist(radius, "radius")
    d1 = _unit(pa, p)          # into corner on l1
    d2 = _unit(p, pb)          # out of corner on l2
    # angle between the two segments at the corner (incoming reversed)
    incoming = (-d1[0], -d1[1])    # direction from P back along l1
    cosang = max(-1.0, min(1.0, incoming[0] * d2[0] + incoming[1] * d2[1]))
    angle = math.acos(cosang)
    if angle <= _EPS or angle >= math.pi - _EPS:
        raise ValidationError("Fillet needs a non-straight, non-degenerate corner.")
    tangent = r / math.tan(angle / 2.0)     # distance from corner to tangent points
    len1 = math.hypot(*_sub(p, pa)); len2 = math.hypot(*_sub(pb, p))
    if tangent >= len1 - _EPS or tangent >= len2 - _EPS:
        raise ValidationError("Fillet radius too large for the incident segments.")
    trim1 = (p[0] - d1[0] * tangent, p[1] - d1[1] * tangent)
    trim2 = (p[0] + d2[0] * tangent, p[1] + d2[1] * tangent)
    # arc center: on the interior side (bisector of the retained segments),
    # at distance r / sin(angle / 2) from the corner.
    bisector = (incoming[0] + d2[0], incoming[1] + d2[1])
    bl = math.hypot(bisector[0], bisector[1])
    if bl <= _EPS:
        raise ValidationError("Fillet needs a non-straight, non-degenerate corner.")
    bisector = (bisector[0] / bl, bisector[1] / bl)
    center = (p[0] + bisector[0] * (r / math.sin(angle / 2.0)),
              p[1] + bisector[1] * (r / math.sin(angle / 2.0)))
    start_ang = math.atan2(trim1[1] - center[1], trim1[0] - center[0])
    end_ang = math.atan2(trim2[1] - center[1], trim2[0] - center[0])
    # clockwise if the sweep from start to end is clockwise
    rs = (trim1[0] - center[0], trim1[1] - center[1])
    re = (trim2[0] - center[0], trim2[1] - center[1])
    clockwise = (rs[0] * re[1] - rs[1] * re[0]) < 0
    return {
        "l1": (pa, trim1),
        "l2": (trim2, pb),
        "arc": {
            "center": center,
            "radius": r,
            "start": trim1,
            "end": trim2,
            "start_angle": start_ang,
            "end_angle": end_ang,
            "clockwise": clockwise,
        },
    }
