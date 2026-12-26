"""Work features: construction planes and axes (no solid).

A work plane is an orthonormal right-handed frame ``{origin, x, y, normal}``;
a work axis is ``{origin, direction}``. Pure Python; no kernel.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import ValidationError
from axion.core.part.feature_objects import Feature

EPS = 1e-9


def _num(value, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValidationError(f"{label} must be a finite number.")
    return float(value)


def _vec3(value, label: str) -> list:
    if not isinstance(value, list) or len(value) < 3:
        raise ValidationError(f"{label} must be a 3-vector.")
    return [_num(value[0], label), _num(value[1], label), _num(value[2], label)]


def _add(a, b): return [a[0] + b[0], a[1] + b[1], a[2] + b[2]]
def _sub(a, b): return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
def _mul(a, s): return [a[0] * s, a[1] * s, a[2] * s]
def _dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def _cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def _len(a): return math.sqrt(_dot(a, a))
def _norm(a):
    length = _len(a)
    if length < EPS:
        raise ValidationError("Vector must be nonzero.")
    return [a[0] / length, a[1] / length, a[2] / length]


def _basis(normal):
    n = _norm(normal)
    helper = [0.0, 0.0, 1.0] if abs(n[2]) < 0.9 else [1.0, 0.0, 0.0]
    x = _norm(_cross(helper, n))
    y = _norm(_cross(n, x))
    return {"x": x, "y": y, "n": n}


ORIGIN_PLANES = {
    "xy": {"id": "xy", "label": "XY", "origin": [0.0, 0.0, 0.0], "x": [1.0, 0.0, 0.0], "y": [0.0, 1.0, 0.0], "normal": [0.0, 0.0, 1.0], "type": "xy"},
    "xz": {"id": "xz", "label": "XZ", "origin": [0.0, 0.0, 0.0], "x": [1.0, 0.0, 0.0], "y": [0.0, 0.0, -1.0], "normal": [0.0, 1.0, 0.0], "type": "xz"},
    "yz": {"id": "yz", "label": "YZ", "origin": [0.0, 0.0, 0.0], "x": [0.0, 1.0, 0.0], "y": [0.0, 0.0, 1.0], "normal": [1.0, 0.0, 0.0], "type": "yz"},
}
ORIGIN_AXES = [
    {"id": "x", "label": "X", "origin": [0.0, 0.0, 0.0], "direction": [1.0, 0.0, 0.0]},
    {"id": "y", "label": "Y", "origin": [0.0, 0.0, 0.0], "direction": [0.0, 1.0, 0.0]},
    {"id": "z", "label": "Z", "origin": [0.0, 0.0, 0.0], "direction": [0.0, 0.0, 1.0]},
]
CENTER_POINT = {"id": "center", "label": "Center", "origin": [0.0, 0.0, 0.0]}


@dataclass
class WorkPlane:
    id: str = "workplane"
    name: str = ""
    origin: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    x: list = field(default_factory=lambda: [1.0, 0.0, 0.0])
    y: list = field(default_factory=lambda: [0.0, 1.0, 0.0])
    type: str = "workplane"

    @property
    def normal(self) -> list:
        return _norm(_cross(self.x, self.y))

    def validate(self) -> None:
        if not isinstance(self.id, str) or not self.id:
            raise ValidationError("work plane id must be a non-empty string.")
        _vec3(self.origin, "origin"); _vec3(self.x, "x"); _vec3(self.y, "y")
        if _len(self.x) < EPS or _len(self.y) < EPS:
            raise ValidationError("Work plane axes must be nonzero.")
        if abs(_dot(_norm(self.x), _norm(self.y))) > 1e-7:
            raise ValidationError("Work plane axes must be orthogonal.")

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "origin": list(self.origin), "x": list(self.x),
                "y": list(self.y), "normal": self.normal, "type": self.type}

    @classmethod
    def from_dict(cls, data: object) -> "WorkPlane":
        return explicit_frame(data)

    def map_point(self, point) -> list:
        """Local (x, y[, z]) on the plane -> world XYZ."""
        p = [float(point[0]), float(point[1]), float(point[2]) if len(point) > 2 else 0.0]
        return _add(self.origin, _add(_mul(self.x, p[0]), _add(_mul(self.y, p[1]), _mul(self.normal, p[2]))))

    def inverse_point(self, world) -> list:
        delta = _sub(world, self.origin)
        return [_dot(delta, self.x), _dot(delta, self.y), _dot(delta, self.normal)]


@dataclass
class WorkAxis:
    id: str = "workaxis"
    name: str = ""
    origin: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    direction: list = field(default_factory=lambda: [0.0, 0.0, 1.0])

    def validate(self) -> None:
        if not isinstance(self.id, str) or not self.id:
            raise ValidationError("work axis id must be a non-empty string.")
        _vec3(self.origin, "origin"); _vec3(self.direction, "direction")
        if _len(self.direction) < EPS:
            raise ValidationError("Work axis direction must be nonzero.")

    def unit_direction(self) -> list:
        return _norm(self.direction)

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "origin": list(self.origin),
                "direction": list(self.direction)}

    @classmethod
    def from_dict(cls, data: Mapping) -> "WorkAxis":
        axis = cls(id=str(data.get("id", "workaxis")), name=str(data.get("name", "")),
                   origin=_vec3(data.get("origin", [0, 0, 0]), "origin"),
                   direction=_vec3(data.get("direction", [0, 0, 1]), "direction"))
        axis.validate()
        return axis


def explicit_frame(plane: object, reversed_: bool = False) -> WorkPlane:
    """Build an orthonormal right-handed frame; re-orthonormalize saved axes."""
    if not isinstance(plane, Mapping):
        raise ValidationError("Invalid sketch plane.")
    kind = plane.get("type")
    if kind in ORIGIN_PLANES:
        p = ORIGIN_PLANES[kind]
        origin = _vec3(plane.get("origin", p["origin"]), "origin") if isinstance(plane.get("origin"), list) else list(p["origin"])
        frame = WorkPlane(id=p["id"], name=p["label"], origin=origin, x=list(p["x"]), y=list(p["y"]), type=kind)
        return _finish_frame(frame, p["normal"], reversed_ or bool(plane.get("reversed")))
    origin = _vec3(plane.get("origin", [0, 0, 0]), "origin") if isinstance(plane.get("origin"), list) else [0.0, 0.0, 0.0]
    x = _vec3(plane["x"], "x") if isinstance(plane.get("x"), list) else None
    y = _vec3(plane["y"], "y") if isinstance(plane.get("y"), list) else None
    normal = _vec3(plane["normal"], "normal") if isinstance(plane.get("normal"), list) else None
    if x is None or y is None:
        basis = _basis(normal or [0, 0, 1])
        x = x or basis["x"]
        y = y or basis["y"]
        normal = normal or basis["n"]
    frame = WorkPlane(id=str(plane.get("id", "workplane")), name=str(plane.get("name", plane.get("label", ""))),
                      origin=origin, x=x, y=y, type=str(kind or "workplane"))
    return _finish_frame(frame, normal or _cross(x, y), reversed_ or bool(plane.get("reversed")))


def _finish_frame(frame: WorkPlane, normal, reversed_: bool) -> WorkPlane:
    x = _norm(frame.x)
    y_orth = _sub(frame.y, _mul(x, _dot(x, frame.y)))
    if _len(y_orth) < EPS:
        y_orth = _cross(normal or [0, 0, 1], x)
    y = _norm(y_orth)
    if reversed_:
        y = _mul(y, -1)
    frame.x = x
    frame.y = y
    frame.validate()
    return frame


def plane_from_face(origin, normal, x_hint=None, reversed_: bool = False) -> WorkPlane:
    """Build a work plane on a planar face; rejects non-finite inputs."""
    origin = _vec3(list(origin), "origin")
    normal = _norm(_vec3(list(normal), "normal"))
    if x_hint is not None:
        x = _norm(_vec3(list(x_hint), "x"))
    else:
        x = _basis(normal)["x"]
    return explicit_frame({"origin": origin, "normal": normal, "x": x, "type": "workplane",
                           "reversed": reversed_})


def origin_frames(origin=None) -> dict:
    """Origin reference frames for a part (XY/XZ/YZ planes + X/Y/Z axes + center)."""
    base = [0.0, 0.0, 0.0] if origin is None else _vec3(list(origin), "origin")
    planes = [WorkPlane.from_dict({**p, "origin": base}).to_dict() for p in ORIGIN_PLANES.values()]
    axes = [dict(a, origin=list(base)) for a in ORIGIN_AXES]
    return {"planes": planes, "axes": axes, "center": {**CENTER_POINT, "origin": list(base)}}


@dataclass
class WorkPlaneFeature(Feature):
    type: str = "workplane"
    plane: dict = field(default_factory=dict)

    def validate(self) -> None:
        super().validate()
        if self.plane:
            explicit_frame(self.plane)

    def to_dict(self) -> dict:
        params = dict(self.plane)
        return {"id": self.id, "type": "workplane", "name": self.name, "suppressed": self.suppressed, "params": params}


@dataclass
class WorkAxisFeature(Feature):
    type: str = "workaxis"
    origin: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    direction: list = field(default_factory=lambda: [0.0, 0.0, 1.0])

    def validate(self) -> None:
        super().validate()
        WorkAxis(id=self.id, origin=self.origin, direction=self.direction).validate()

    def to_dict(self) -> dict:
        return {"id": self.id, "type": "workaxis", "name": self.name, "suppressed": self.suppressed,
                "params": {"origin": list(self.origin), "direction": list(self.direction)}}
