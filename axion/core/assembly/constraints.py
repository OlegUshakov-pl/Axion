"""Assembly (spatial) constraints model and validation.

Typed, serializable constraint records for the ``axion.core.assembly``
document. Validation is pure Python; the actual 3D solve stays in the kernel /
frontend until its migration phase, and is reported honestly.
"""
from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import ValidationError

ASSEMBLY_CONSTRAINT_TYPES = frozenset({
    "coincident", "distance", "distance-x", "distance-y", "distance-z",
    "fixed-point", "fixed-entity", "parallel", "same-direction", "opposed",
    "perpendicular", "angle", "equal-length", "length-ratio", "point-on-line",
    "point-plane", "plane-mate", "coaxial", "midpoint", "symmetric", "hinge",
    "slider", "fastened",
})
DIMENSIONAL_TYPES = frozenset({
    "distance", "distance-x", "distance-y", "distance-z", "point-plane", "plane-mate",
    "angle", "length-ratio",
})
JOINT_TYPES = frozenset({"hinge", "slider"})
RIGID_ENTITIES = frozenset({"MESH", "INSERT"})
FLEXIBLE_ENTITIES = frozenset({"LINE", "POLYLINE", "POINT"})
SYMMETRIC_ARITY = {"symmetric": 3}
TYPE_ARITY = {name: count for name, count in {
    "coincident": 2, "distance": 2, "distance-x": 2, "distance-y": 2, "distance-z": 2,
    "fixed-point": 1, "fixed-entity": 1, "parallel": 2, "same-direction": 2, "opposed": 2,
    "perpendicular": 2, "angle": 2, "equal-length": 2, "length-ratio": 2, "point-on-line": 2,
    "point-plane": 2, "plane-mate": 2, "coaxial": 2, "midpoint": 2, "symmetric": 3,
    "hinge": 2, "slider": 2, "fastened": 2,
}.items()}
REF_KEYS = ("a", "b", "c")
REF_POINTS = ("center", "position", "start", "end", "mid")
IDENTIFIER = re.compile(r"^[-\w.:]{1,128}$")

LIMITS = {"variables": 192, "scalars": 768, "constraints": 256, "parameters": 128, "iterations": 100}
SPATIAL_VERSION = 1


@dataclass
class ConstraintRef:
    entity: str | None = None
    world: list | None = None
    point: object = None
    local: list | None = None
    axis: list | None = None

    def validate(self) -> None:
        if bool(self.entity) == bool(self.world):
            raise ValidationError("Choose one entity reference or world datum.")
        if self.axis is not None:
            _vec3(self.axis, "axis")
        if self.world is not None:
            _vec3(self.world, "world")

    def to_dict(self) -> dict:
        data: dict = {}
        if self.entity is not None:
            data["entity"] = self.entity
        if self.world is not None:
            data["world"] = list(self.world)
        if self.point is not None:
            data["point"] = self.point
        if self.local is not None:
            data["local"] = list(self.local)
        if self.axis is not None:
            data["axis"] = list(self.axis)
        return data

    @classmethod
    def from_dict(cls, data: object) -> "ConstraintRef":
        if not isinstance(data, Mapping):
            raise ValidationError("Constraint reference must be an object.")
        ref = cls(entity=data.get("entity"), world=data.get("world"), point=data.get("point"),
                  local=data.get("local"), axis=data.get("axis"))
        ref.validate()
        return ref


@dataclass
class AssemblyConstraint:
    id: str
    type: str
    a: ConstraintRef | None = None
    b: ConstraintRef | None = None
    c: ConstraintRef | None = None
    value: float | str | None = None
    suppressed: bool = False
    measure_axis: list | None = None
    limits: dict | None = None
    drive: dict | None = None
    internal: bool | None = None
    name: str | None = None

    def validate(self, entity_ids: set | None = None) -> None:
        if not isinstance(self.id, str) or not IDENTIFIER.match(self.id):
            raise ValidationError("Invalid spatial constraint identifier.")
        if self.type not in ASSEMBLY_CONSTRAINT_TYPES:
            raise ValidationError(f"Unsupported assembly constraint type: {self.type!r}.")
        if self.suppressed is not None and not isinstance(self.suppressed, bool):
            raise ValidationError("Invalid spatial suppression.")
        arity = TYPE_ARITY[self.type]
        for slot in range(arity):
            ref = getattr(self, REF_KEYS[slot])
            if ref is None:
                raise ValidationError(f"Constraint {self.type} requires reference {REF_KEYS[slot].upper()}.")
            ref.validate()
            if ref.entity is not None and entity_ids is not None and ref.entity not in entity_ids:
                raise ValidationError("Constraint references a missing entity.")
        if self.measure_axis is not None:
            _vec3(self.measure_axis, "measureAxis")
        if self.value is not None:
            if isinstance(self.value, bool):
                raise ValidationError("Invalid dimensional value.")
            if isinstance(self.value, (int, float)) and not math.isfinite(float(self.value)):
                raise ValidationError("Invalid dimensional value.")
            if isinstance(self.value, str) and len(self.value) > 512:
                raise ValidationError("Invalid dimensional expression.")
        if self.limits is not None and not isinstance(self.limits, Mapping):
            raise ValidationError("Invalid joint limits.")
        if self.drive is not None and not isinstance(self.drive, Mapping):
            raise ValidationError("Invalid joint drive.")
        if self.type in JOINT_TYPES and self.limits:
            _validate_limits(self.limits)

    def to_dict(self) -> dict:
        data: dict = {"id": self.id, "type": self.type}
        if self.a is not None:
            data["a"] = self.a.to_dict()
        if self.b is not None:
            data["b"] = self.b.to_dict()
        if self.c is not None:
            data["c"] = self.c.to_dict()
        if self.value is not None:
            data["value"] = self.value
        if self.suppressed:
            data["suppressed"] = True
        if self.measure_axis is not None:
            data["measureAxis"] = list(self.measure_axis)
        if self.limits is not None:
            data["limits"] = dict(self.limits)
        if self.drive is not None:
            data["drive"] = dict(self.drive)
        if self.internal is not None:
            data["internal"] = self.internal
        if self.name is not None:
            data["name"] = self.name
        return data

    @classmethod
    def from_dict(cls, data: object) -> "AssemblyConstraint":
        if not isinstance(data, Mapping):
            raise ValidationError("Assembly constraint must be an object.")
        constraint = cls(
            id=str(data.get("id", "")),
            type=str(data.get("type", "")),
            a=ConstraintRef.from_dict(data["a"]) if isinstance(data.get("a"), Mapping) else None,
            b=ConstraintRef.from_dict(data["b"]) if isinstance(data.get("b"), Mapping) else None,
            c=ConstraintRef.from_dict(data["c"]) if isinstance(data.get("c"), Mapping) else None,
            value=data.get("value"), suppressed=bool(data.get("suppressed", False)),
            measure_axis=data.get("measureAxis"), limits=data.get("limits"),
            drive=data.get("drive"), internal=data.get("internal"), name=data.get("name"),
        )
        return constraint


def _vec3(value, label: str) -> list:
    if not isinstance(value, list) or len(value) < 3:
        raise ValidationError(f"{label} must be a 3-vector.")
    try:
        result = [float(v) for v in value[:3]]
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{label} must contain numbers.") from error
    if any(not math.isfinite(v) for v in result):
        raise ValidationError(f"{label} must be finite.")
    return result


def _validate_limits(limits: Mapping) -> None:
    for key in ("min", "max"):
        if key in limits:
            value = limits[key]
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(float(value)):
                raise ValidationError("Invalid joint limit value.")


@dataclass
class SpatialConstraints:
    version: int = SPATIAL_VERSION
    enabled: bool = True
    units: str = "mm"
    constraints: list = field(default_factory=list)
    parameters: list = field(default_factory=list)

    def validate(self, entity_ids: set | None = None) -> None:
        if self.version != SPATIAL_VERSION:
            raise ValidationError("Unsupported spatial constraint version.")
        if not isinstance(self.enabled, bool):
            raise ValidationError("Invalid spatial constraint settings.")
        if len(self.constraints) > LIMITS["constraints"]:
            raise ValidationError(f"At most {LIMITS['constraints']} spatial constraints.")
        if len(self.parameters) > LIMITS["parameters"]:
            raise ValidationError(f"At most {LIMITS['parameters']} spatial parameters.")
        ids: set = set()
        for constraint in self.constraints:
            checked = constraint if isinstance(constraint, AssemblyConstraint) else AssemblyConstraint.from_dict(constraint)
            if checked.id in ids:
                raise ValidationError("Duplicate spatial constraint id.")
            ids.add(checked.id)
            checked.validate(entity_ids)

    def to_dict(self) -> dict:
        return {"version": self.version, "enabled": self.enabled, "units": self.units,
                "constraints": [c.to_dict() if isinstance(c, AssemblyConstraint) else dict(c) for c in self.constraints],
                "parameters": list(self.parameters)}

    @classmethod
    def from_dict(cls, data: object) -> "SpatialConstraints":
        if not isinstance(data, Mapping):
            raise ValidationError("Spatial constraint settings must be an object.")
        return cls(version=data.get("version", SPATIAL_VERSION), enabled=bool(data.get("enabled", True)),
                   units=str(data.get("units", "mm")), constraints=list(data.get("constraints", [])),
                   parameters=list(data.get("parameters", [])))
