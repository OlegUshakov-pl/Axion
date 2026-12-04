"""SketchPlane (Sprint 1, section 2.1).

A serializable orthonormal sketch plane. ``type`` matches section 2.1:
``origin_xy | origin_yz | origin_xz | work_plane | planar_face``. ``source_ref``
is a work-plane id OR ``feature_id:face_id`` for a face-based sketch. On face
change / rebuild the plane must be re-resolved; if the face is gone the sketch
becomes ``broken`` with reason ``face_not_found`` (see :class:`ProjectedEntity`
for the per-entity analogue), not a crash.

Note: ``axion.core.part.work_features.WorkPlane`` already provides a part-level
orthonormal frame (+ ``plane_from_face``); this is the core *sketch* type and
keeps the section-2.1 field names. ``project`` maps a 3D point to sketch-local
2D coordinates.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from axion.core.errors import ValidationError

Vec3 = tuple[float, float, float]
Point2 = tuple[float, float]

PLANE_TYPES = frozenset({"origin_xy", "origin_yz", "origin_xz", "work_plane", "planar_face"})

_EPS = 1e-12


def _v3(value: object, name: str) -> Vec3:
    try:
        x = float(value[0]); y = float(value[1]); z = float(value[2])  # type: ignore[index]
    except (TypeError, ValueError, IndexError, KeyError) as error:
        raise ValidationError(f"{name} must be a 3D vector [x, y, z].") from error
    if not (math.isfinite(x) and math.isfinite(y) and math.isfinite(z)):
        raise ValidationError(f"{name} must contain finite numbers.")
    return (x, y, z)


def _dot(a: Vec3, b: Vec3) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a: Vec3, b: Vec3) -> Vec3:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a: Vec3) -> float:
    return math.sqrt(_dot(a, a))


def _unit(a: Vec3, name: str) -> Vec3:
    n = _norm(a)
    if n <= _EPS:
        raise ValidationError(f"{name} must be a non-zero vector.")
    return (a[0] / n, a[1] / n, a[2] / n)


@dataclass
class SketchPlane:
    """Orthonormal sketch plane (section 2.1)."""

    type: str = "origin_xy"
    source_ref: str | None = None
    origin: Vec3 = (0.0, 0.0, 0.0)
    normal: Vec3 = (0.0, 0.0, 1.0)
    x_axis: Vec3 = (1.0, 0.0, 0.0)
    y_axis: Vec3 = (0.0, 1.0, 0.0)
    base_plane: str | None = None

    def __post_init__(self) -> None:
        if self.type not in PLANE_TYPES:
            raise ValidationError(f"Unknown sketch plane type: {self.type!r}.")
        self.origin = _v3(self.origin, "origin")
        self.normal = _unit(_v3(self.normal, "normal"), "normal")
        self.x_axis = _v3(self.x_axis, "x_axis")
        self.y_axis = _v3(self.y_axis, "y_axis")
        self._reorthonormalize()

    def _reorthonormalize(self) -> None:
        n = self.normal
        # x_axis perpendicular to normal; re-orthonormalize; right-handed.
        x = self.x_axis
        x = (x[0] - _dot(x, n) * n[0], x[1] - _dot(x, n) * n[1], x[2] - _dot(x, n) * n[2])
        if _norm(x) <= _EPS:
            # pick any axis not parallel to n; project onto plane next
            seed = (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)
            x = (seed[0] - _dot(seed, n) * n[0], seed[1] - _dot(seed, n) * n[1], seed[2] - _dot(seed, n) * n[2])
        x = _unit(x, "x_axis")
        y = _cross(n, x)  # right-handed: x × y = normal
        self.x_axis = x
        self.y_axis = _unit(y, "y_axis")

    # --------------------------------------------------------------- builders
    @classmethod
    def origin_xy(cls) -> "SketchPlane":
        return cls(type="origin_xy", normal=(0, 0, 1), x_axis=(1, 0, 0))

    @classmethod
    def origin_yz(cls) -> "SketchPlane":
        return cls(type="origin_yz", normal=(1, 0, 0), x_axis=(0, 1, 0))

    @classmethod
    def origin_xz(cls) -> "SketchPlane":
        return cls(type="origin_xz", normal=(0, -1, 0), x_axis=(1, 0, 0))

    @classmethod
    def from_face(cls, origin: object, normal: object, x_axis: object | None = None,
                  source_ref: str | None = None) -> "SketchPlane":
        """Sketch-on-face: origin at face origin/selected point, normal=face normal.

        ``x_axis`` optional hint; re-orthonormalized. If a referenced face is
        gone, callers must mark the sketch ``broken``/``face_not_found`` rather
        than construct an invalid plane.
        """
        n = _unit(_v3(normal, "normal"), "normal")
        x = _v3(x_axis, "x_axis") if x_axis is not None else (1.0, 0.0, 0.0)
        return cls(type="planar_face", source_ref=source_ref, origin=_v3(origin, "origin"),
                   normal=n, x_axis=x)

    # --------------------------------------------------------------- geometry
    def project(self, point: object) -> Point2:
        """Map a 3D point to sketch-local 2D (x_axis, y_axis) coordinates."""
        p = _v3(point, "point")
        d = (p[0] - self.origin[0], p[1] - self.origin[1], p[2] - self.origin[2])
        return (_dot(d, self.x_axis), _dot(d, self.y_axis))

    def to_3d(self, point2d: object) -> Vec3:
        """Map sketch-local 2D back to 3D on the plane."""
        try:
            u = float(point2d[0]); v = float(point2d[1])  # type: ignore[index]
        except (TypeError, ValueError, IndexError, KeyError) as error:
            raise ValidationError("2D point must be [u, v].") from error
        return (
            self.origin[0] + u * self.x_axis[0] + v * self.y_axis[0],
            self.origin[1] + u * self.x_axis[1] + v * self.y_axis[1],
            self.origin[2] + u * self.x_axis[2] + v * self.y_axis[2],
        )

    def to_dict(self) -> dict:
        return {
            "type": self.type,
            "source_ref": self.source_ref,
            "origin": list(self.origin),
            "normal": list(self.normal),
            "x_axis": list(self.x_axis),
            "y_axis": list(self.y_axis),
            "base_plane": self.base_plane,
        }

    @classmethod
    def from_dict(cls, data: object) -> "SketchPlane":
        if not isinstance(data, dict):
            raise ValidationError("Sketch plane must be an object.")
        return cls(
            type=data.get("type", "origin_xy"),
            source_ref=data.get("source_ref"),
            origin=_v3(data.get("origin", (0, 0, 0)), "origin"),
            normal=_v3(data.get("normal", (0, 0, 1)), "normal"),
            x_axis=_v3(data.get("x_axis", (1, 0, 0)), "x_axis"),
            y_axis=_v3(data.get("y_axis", (0, 1, 0)), "y_axis"),
            base_plane=data.get("base_plane"),
        )
