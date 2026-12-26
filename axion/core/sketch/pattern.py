"""Sketch pattern (Sprint 1, section 3.5).

Copy entities in a linear or circular array. Core, kernel-independent. Scope
(explicit): ``LINE`` / ``POLYLINE`` / ``CIRCLE`` / ``POINT``; returns copies
(including the original at index 0); construction flag preserved; input not
mutated. Feature-level patterns (Pattern feature, multi-feature) are Sprint 2.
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


def _check_count(count: object) -> int:
    try:
        n = int(count)  # type: ignore[arg-type]
    except (TypeError, ValueError) as error:
        raise ValidationError("count must be an integer.") from error
    if n < 1 or n != float(count):  # type: ignore[arg-type]
        raise ValidationError("count must be a positive integer.")
    return n


def _shift_point(p: Point, dx: float, dy: float) -> Point:
    return (p[0] + dx, p[1] + dy)


def _rot_point(p: Point, center: Point, ang: float) -> Point:
    c = math.cos(ang); s = math.sin(ang)
    x = p[0] - center[0]; y = p[1] - center[1]
    return (center[0] + x * c - y * s, center[1] + x * s + y * c)


def _map_entity(entity: Mapping, fn) -> dict:
    etype = str(entity.get("type", "")).upper()
    out = dict(entity)
    out["type"] = etype
    if etype == "POINT":
        pos = _p(entity.get("position", (entity.get("points") or [[0, 0]])[0]))
        r = fn(pos)
        out["position"] = [r[0], r[1]]
        return out
    if etype in ("LINE", "POLYLINE"):
        out["points"] = [[r[0], r[1]] for r in (fn(_p(p)) for p in (entity.get("points") or []))]
        return out
    if etype == "CIRCLE":
        c = fn(_p(entity.get("center", [0, 0])))
        out["center"] = [c[0], c[1]]
        return out
    raise ValidationError(f"Pattern does not support entity type {etype!r}.")


def pattern_linear(entity: Mapping, dx: object, dy: object, count: object) -> list[dict]:
    """Linear array: ``count`` copies spaced ``(dx, dy)``; includes original."""
    if not isinstance(entity, Mapping):
        raise ValidationError("Sketch entity must be an object.")
    n = _check_count(count)
    try:
        sx = float(dx); sy = float(dy)  # type: ignore[arg-type]
    except (TypeError, ValueError) as error:
        raise ValidationError("Linear pattern spacing must be numbers.") from error
    if not (math.isfinite(sx) and math.isfinite(sy)):
        raise ValidationError("Linear pattern spacing must be finite.")
    return [_map_entity(entity, lambda p, i=i: _shift_point(p, sx * i, sy * i)) for i in range(n)]


def pattern_circular(entity: Mapping, center: object, count: object,
                     total_angle_degrees: object = 360.0) -> list[dict]:
    """Circular array about ``center``; ``count`` copies over ``total_angle``.

    ``total_angle_degrees=360`` gives a full turn with no duplicate at the seam
    (step = total/count); a partial angle uses step = total/(count-1) when
    count>1. Includes original at index 0.
    """
    if not isinstance(entity, Mapping):
        raise ValidationError("Sketch entity must be an object.")
    n = _check_count(count)
    c = _p(center)
    try:
        total = math.radians(float(total_angle_degrees))  # type: ignore[arg-type]
    except (TypeError, ValueError) as error:
        raise ValidationError("total_angle_degrees must be a number.") from error
    if not math.isfinite(total):
        raise ValidationError("total_angle_degrees must be finite.")
    full_turn = abs(abs(total) - 2 * math.pi) <= 1e-9
    if full_turn or n == 1:
        step = total / n
    else:
        step = total / (n - 1)
    return [_map_entity(entity, lambda p, i=i: _rot_point(p, c, step * i)) for i in range(n)]
