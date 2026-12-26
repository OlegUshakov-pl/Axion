"""Sketch mirror (Sprint 1, section 3.5).

Reflect geometry about a line or a point. Core, kernel-independent. Scope
(explicit): ``LINE``, ``POLYLINE``, ``CIRCLE`` (and standalone points). Mirror
preserves construction flag; orientation is reversed by reflection (callers /
profile validation handle winding). Feature-level mirror of *features* is a
Part concern (Sprint 2); this mirrors sketch entities.

Not implemented here: ARC/SPLINE mirroring (kernel rebind), pattern, trim
interactions.
"""
from __future__ import annotations

import math
from collections.abc import Mapping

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


def mirror_point_about_point(point: object, center: object) -> Point:
    """Point symmetry: reflect ``point`` through ``center``."""
    px, py = _p(point); cx, cy = _p(center)
    return (2 * cx - px, 2 * cy - py)


def mirror_point(point: object, a: object, b: object) -> Point:
    """Reflect ``point`` across the infinite line through ``a`` and ``b``."""
    px, py = _p(point); ax, ay = _p(a); bx, by = _p(b)
    dx = bx - ax; dy = by - ay
    length2 = dx * dx + dy * dy
    if length2 <= _EPS:
        raise ValidationError("Mirror line is degenerate.")
    # projection of (p - a) onto unit direction
    t = ((px - ax) * dx + (py - ay) * dy) / length2
    proj_x = ax + t * dx; proj_y = ay + t * dy
    return (2 * proj_x - px, 2 * proj_y - py)


def mirror_entity(entity: Mapping, a: object, b: object) -> dict:
    """Return a mirrored copy of a LINE / POLYLINE / CIRCLE / POINT entity.

    Mirror axis is the infinite line through ``a`` and ``b``. Input not mutated.
    """
    if not isinstance(entity, Mapping):
        raise ValidationError("Sketch entity must be an object.")
    etype = str(entity.get("type", "")).upper()
    out = dict(entity)
    out["type"] = etype

    if etype in ("POINT",):
        pos = _p(entity.get("position", entity.get("points", [[0, 0]])[0]))
        reflected = mirror_point(pos, a, b)
        out["position"] = [reflected[0], reflected[1]]
        return out

    if etype in ("LINE", "POLYLINE"):
        pts = [_p(p) for p in (entity.get("points") or [])]
        if len(pts) < 2:
            raise ValidationError(f"{etype} requires at least two points.")
        mirrored = [mirror_point(p, a, b) for p in pts]
        out["points"] = [[x, y] for (x, y) in mirrored]
        return out

    if etype == "CIRCLE":
        center = mirror_point(entity.get("center", [0, 0]), a, b)
        out["center"] = [center[0], center[1]]
        return out

    raise ValidationError(f"Mirror does not support entity type {etype!r}.")
