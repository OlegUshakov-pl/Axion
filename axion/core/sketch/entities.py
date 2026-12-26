"""Sketch entity model.

A sketch is a set of 2D entities on a named plane. Geometry math stays in the
frontend/kernel for now; this module provides a clean, serializable structure
and validation so sketches can move through the headless core.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import ValidationError

ENTITY_TYPES = frozenset({"POINT", "LINE", "POLYLINE", "CIRCLE", "ARC", "SPLINE"})
PLANE_TYPES = frozenset({
    # Canonical TASK-3 types (documented once, used everywhere).
    "origin_xy", "origin_yz", "origin_xz",
    # Legacy aliases still persisted in older .kcad / .axprt files.
    "xy", "xz", "yz", "workplane", "explicit",
})


def _point(value: object, field_name: str) -> list:
    if not isinstance(value, list) or len(value) < 2:
        raise ValidationError(f"{field_name} must be a 2D point [x, y].")
    try:
        return [float(value[0]), float(value[1])]
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{field_name} must contain numbers.") from error


@dataclass
class SketchEntity:
    id: str
    type: str
    construction: bool = False
    points: list = field(default_factory=list)
    center: list | None = None
    radius: float | None = None
    closed: bool = False

    def validate(self) -> None:
        if not self.id or not isinstance(self.id, str):
            raise ValidationError("entity.id must be a non-empty string.")
        if self.type not in ENTITY_TYPES:
            raise ValidationError(f"Unsupported sketch entity type: {self.type!r}.")
        if self.type in ("LINE",) and len(self.points) < 2:
            raise ValidationError("LINE requires two points.")
        if self.type == "POLYLINE" and len(self.points) < 2:
            raise ValidationError("POLYLINE requires at least two points.")
        if self.type in ("CIRCLE", "ARC"):
            if self.center is None or len(self.center) < 2:
                raise ValidationError(f"{self.type} requires a center.")
            if self.radius is None or self.radius <= 0:
                raise ValidationError(f"{self.type} requires a positive radius.")

    def to_dict(self) -> dict:
        return {
            "id": self.id, "type": self.type, "construction": self.construction,
            "points": list(self.points), "center": self.center,
            "radius": self.radius, "closed": self.closed,
        }

    @classmethod
    def from_dict(cls, data: object) -> "SketchEntity":
        if not isinstance(data, Mapping):
            raise ValidationError("Sketch entity must be an object.")
        entity = cls(
            id=str(data.get("id", "")),
            type=str(data.get("type", "")).upper(),
            construction=bool(data.get("construction", False)),
            points=[_point(p, "points[]") for p in data.get("points", [])] if isinstance(data.get("points"), list) else [],
            center=_point(data["center"], "center") if data.get("center") is not None else None,
            radius=float(data["radius"]) if data.get("radius") is not None else None,
            closed=bool(data.get("closed", False)),
        )
        entity.validate()
        return entity


@dataclass
class Sketch:
    id: str
    name: str = "Sketch"
    plane: dict = field(default_factory=lambda: {"type": "xy"})
    entities: list = field(default_factory=list)

    def validate(self) -> None:
        if not self.id:
            raise ValidationError("sketch.id must be a non-empty string.")
        plane_type = self.plane.get("type", "xy")
        if plane_type not in PLANE_TYPES:
            raise ValidationError(f"Unsupported sketch plane type: {plane_type!r}.")
        for entity in self.entities:
            entity.validate()

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "plane": self.plane,
                "entities": [entity.to_dict() for entity in self.entities]}

    @classmethod
    def from_dict(cls, data: object) -> "Sketch":
        if not isinstance(data, Mapping):
            raise ValidationError("Sketch must be an object.")
        sketch = cls(
            id=str(data.get("id", "")),
            name=str(data.get("name", "Sketch")),
            plane=dict(data.get("plane", {"type": "xy"})) if isinstance(data.get("plane"), Mapping) else {"type": "xy"},
            entities=[SketchEntity.from_dict(item) for item in data.get("entities", [])]
            if isinstance(data.get("entities"), list) else [],
        )
        sketch.validate()
        return sketch

    @property
    def profile_entities(self) -> list:
        return [entity for entity in self.entities if not entity.construction]
