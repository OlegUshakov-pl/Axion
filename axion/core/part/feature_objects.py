"""Typed core feature objects for part modeling.

Each feature is a serializable dataclass that round-trips to the legacy
feature-dict form consumed by :func:`axion.core.part.rebuild.rebuild`, and
validates its own parameters in pure Python (no kernel required).
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import ValidationError
from axion.core.part.features import BOOLEAN_OPERATIONS, validate_feature

EXTRUDE_DIRECTIONS = frozenset({"one", "both", "symmetric", "two-distances", "two"})
HOLE_TYPES = frozenset({"simple", "counterbore", "countersink"})
HOLE_OPERATIONS = frozenset({"join", "cut", "intersect"})
MAX_HOLE_POINTS = 64


def _positive(value, label: str, *, allow_zero: bool = False) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or value in (float("inf"), float("-inf")):
        raise ValidationError(f"{label} must be a finite number.")
    number = float(value)
    if allow_zero:
        if number < 0:
            raise ValidationError(f"{label} must not be negative.")
    elif number <= 0:
        raise ValidationError(f"{label} must be positive.")
    return number


def _vector(value, label: str, size: int = 3) -> list:
    if not isinstance(value, list) or len(value) < size:
        raise ValidationError(f"{label} must be a {size}-vector.")
    try:
        result = [float(v) for v in value[:size]]
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{label} must contain numbers.") from error
    if any(v != v for v in result):
        raise ValidationError(f"{label} must not contain NaN.")
    return result


@dataclass
class Feature:
    id: str
    name: str | None = None
    suppressed: bool = False
    type: str = ""
    params: dict = field(default_factory=dict)

    def validate(self) -> None:
        validate_feature(self.to_dict())

    def to_dict(self) -> dict:
        record = {"id": self.id, "type": self.type, "suppressed": self.suppressed,
                  "params": dict(self.params)}
        if self.name is not None:
            record["name"] = self.name
        return record

    @classmethod
    def from_dict(cls, data: object) -> "Feature":
        return feature_from_dict(data)


@dataclass
class ExtrudeFeature(Feature):
    type: str = "extrude"
    sketch: str | None = None
    profile: object = None
    holes: list = field(default_factory=list)
    vector: list = field(default_factory=lambda: [0.0, 0.0, 10.0])
    distance: float = 10.0
    distance2: float | None = None
    direction: str = "one"
    taper: float = 0.0
    operation: str = "new"
    origin: list | None = None
    symmetric: bool = False
    # Section 4.2 explicit aliases (kernel reads symmetric/direction; no new kernel modes):
    midplane: bool = False        # alias of symmetric
    two_sided: bool = False       # two-sided; maps to direction 'both' when not symmetric
    # Section 4.2 termination options:
    extent: str = "distance"      # distance | to-face | up-to-vertex | through-all | to-next
    to_face: object = None        # face reference {id} / {fingerprint} on target body
    to_vertex: object = None      # vertex reference {id} / {fingerprint} on target body
    target: str | None = None     # target body id/name (defaults to last body)

    def validate(self) -> None:
        super().validate()
        if self.direction not in EXTRUDE_DIRECTIONS:
            raise ValidationError(f"Unknown extrude direction: {self.direction!r}.")
        if self.operation not in BOOLEAN_OPERATIONS:
            raise ValidationError(f"operation must be one of {sorted(BOOLEAN_OPERATIONS)}.")
        _vector(self.vector, "extrusion vector")
        if all(abs(v) < 1e-12 for v in _vector(self.vector, "extrusion vector")):
            raise ValidationError("Extrusion vector must be nonzero.")
        if not isinstance(self.taper, (int, float)) or isinstance(self.taper, bool) or not -80 <= float(self.taper) <= 80:
            raise ValidationError("taper must be within -80..80.")
        _positive(self.distance, "extrude distance")
        if self.distance2 is not None:
            _positive(self.distance2, "second extrude distance")
        if not isinstance(self.holes, list):
            raise ValidationError("holes must be a list.")
        if self.extent not in ("distance", "to-face", "up-to-vertex", "through-all", "to-next"):
            raise ValidationError(f"Unknown extrude extent: {self.extent!r}.")
        if self.extent in ("to-face", "up-to-vertex"):
            reference = self.to_face if self.extent == "to-face" else self.to_vertex
            if reference is not None and not isinstance(reference, (Mapping, int)):
                raise ValidationError("toFace/toVertex must be a topology reference or index.")

    def to_dict(self) -> dict:
        symmetric = self.symmetric or self.midplane
        direction = self.direction
        if symmetric:
            direction = "symmetric"
        elif self.two_sided and direction == "one":
            direction = "both"
        params = {"vector": list(self.vector), "distance": self.distance, "taper": self.taper,
                  "direction": direction, "operation": self.operation, "holes": list(self.holes),
                  "symmetric": symmetric}
        if self.sketch is not None:
            params["sketch"] = self.sketch
        if self.profile is not None:
            params["profile"] = self.profile
        if self.origin is not None:
            params["origin"] = list(self.origin)
        if self.distance2 is not None:
            params["distance2"] = self.distance2
        if self.extent != "distance":
            params["extent"] = self.extent
        if self.to_face is not None:
            params["toFace"] = dict(self.to_face) if isinstance(self.to_face, Mapping) else self.to_face
        if self.to_vertex is not None:
            params["toVertex"] = dict(self.to_vertex) if isinstance(self.to_vertex, Mapping) else self.to_vertex
        if self.target is not None:
            params["target"] = self.target
        return {"id": self.id, "type": "extrude", "name": self.name, "suppressed": self.suppressed, "params": params}


@dataclass
class RevolveFeature(Feature):
    type: str = "revolve"
    sketch: str | None = None
    profile: object = None
    holes: list = field(default_factory=list)
    angle: float = 360.0
    axis_start: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    axis_end: list = field(default_factory=lambda: [0.0, 0.0, 1.0])
    operation: str = "new"
    symmetric: bool = False   # section 4.2: symmetric revolve about... axis

    def validate(self) -> None:
        super().validate()
        if self.operation not in BOOLEAN_OPERATIONS:
            raise ValidationError(f"operation must be one of {sorted(BOOLEAN_OPERATIONS)}.")
        if not isinstance(self.angle, (int, float)) or isinstance(self.angle, bool) or not 0.01 <= float(self.angle) <= 360:
            raise ValidationError("angle must be within 0.01..360.")
        _vector(self.axis_start, "axisStart")
        _vector(self.axis_end, "axisEnd")
        if self.axis_start == self.axis_end:
            raise ValidationError("Revolve axis start and end must differ.")

    def to_dict(self) -> dict:
        params = {"angle": self.angle, "axisStart": list(self.axis_start),
                  "axisEnd": list(self.axis_end), "operation": self.operation, "holes": list(self.holes),
                  "symmetric": self.symmetric}
        if self.sketch is not None:
            params["sketch"] = self.sketch
        if self.profile is not None:
            params["profile"] = self.profile
        return {"id": self.id, "type": "revolve", "name": self.name, "suppressed": self.suppressed, "params": params}


@dataclass
class HoleFeature(Feature):
    type: str = "hole"
    points: list = field(default_factory=list)
    diameter: float = 1.0
    depth: float = 1.0
    direction: list = field(default_factory=lambda: [0.0, 0.0, -1.0])
    hole_type: str = "simple"
    head_diameter: float | None = None
    head_depth: float | None = None
    angle: float = 90.0
    operation: str = "cut"
    sketch: str | None = None
    body: str | None = None
    through_all: bool = False   # section 4.2: through-all (depth not required)

    def validate(self) -> None:
        super().validate()
        if self.hole_type not in HOLE_TYPES:
            raise ValidationError(f"Unknown hole type: {self.hole_type!r}.")
        if self.operation not in HOLE_OPERATIONS:
            raise ValidationError("A hole must join, cut or intersect an existing body.")
        _positive(self.diameter, "hole diameter")
        if not self.through_all:
            _positive(self.depth, "hole depth")
        direction = _vector(self.direction, "hole direction")
        if sum(v * v for v in direction) < 1e-12:
            raise ValidationError("Hole direction must be nonzero.")
        if not isinstance(self.points, list) or not self.points or len(self.points) > MAX_HOLE_POINTS:
            raise ValidationError(f"Hole needs 1..{MAX_HOLE_POINTS} placement points (or a sketch).")
        if self.hole_type == "counterbore":
            _positive(self.head_diameter, "counterbore diameter")
            _positive(self.head_depth, "counterbore depth")
            if self.head_diameter <= self.diameter:
                raise ValidationError("Counterbore diameter must exceed the hole diameter.")
        if self.hole_type == "countersink":
            _positive(self.head_diameter, "countersink diameter")
            if not isinstance(self.angle, (int, float)) or isinstance(self.angle, bool) or not 10 <= float(self.angle) <= 170:
                raise ValidationError("countersink angle must be within 10..170.")
            if self.head_diameter <= self.diameter:
                raise ValidationError("Countersink diameter must exceed the hole diameter.")

    def to_dict(self) -> dict:
        params = {"points": [list(p) for p in self.points], "diameter": self.diameter, "depth": self.depth,
                  "direction": list(self.direction), "type": self.hole_type, "operation": self.operation}
        if self.through_all:
            params["throughAll"] = True
        if self.head_diameter is not None:
            params["headDiameter"] = self.head_diameter
        if self.head_depth is not None:
            params["headDepth"] = self.head_depth
        if self.hole_type == "countersink":
            params["angle"] = self.angle
        if self.sketch is not None:
            params["sketch"] = self.sketch
        if self.body is not None:
            params["body"] = self.body
        return {"id": self.id, "type": "hole", "name": self.name, "suppressed": self.suppressed, "params": params}


@dataclass
class FilletFeature(Feature):
    type: str = "fillet"
    radius: float = 1.0
    edges: list = field(default_factory=list)
    body: str | None = None

    def validate(self) -> None:
        super().validate()
        _positive(self.radius, "radius")
        if not isinstance(self.edges, list):
            raise ValidationError("edges must be a list.")

    def to_dict(self) -> dict:
        params = {"radius": self.radius, "edges": list(self.edges)}
        if self.body is not None:
            params["body"] = self.body
        return {"id": self.id, "type": "fillet", "name": self.name, "suppressed": self.suppressed, "params": params}


@dataclass
class ChamferFeature(Feature):
    type: str = "chamfer"
    distance: float = 1.0
    distance2: float | None = None
    edges: list = field(default_factory=list)
    body: str | None = None
    # section 4.2: distance-distance OR distance-angle
    angle: float | None = None
    mode: str = "distance-distance"   # "distance-distance" | "distance-angle"

    def validate(self) -> None:
        super().validate()
        _positive(self.distance, "distance")
        if self.mode not in ("distance-distance", "distance-angle"):
            raise ValidationError(f"Unknown chamfer mode: {self.mode!r}.")
        if self.mode == "distance-angle":
            if not isinstance(self.angle, (int, float)) or isinstance(self.angle, bool) or not 0.01 <= float(self.angle) <= 179.99:
                raise ValidationError("distance-angle chamfer angle must be within 0.01..179.99.")
        elif self.distance2 is not None:
            _positive(self.distance2, "second distance")
        if not isinstance(self.edges, list):
            raise ValidationError("edges must be a list.")

    def to_dict(self) -> dict:
        params = {"distance": self.distance, "edges": list(self.edges), "mode": self.mode}
        if self.distance2 is not None:
            params["distance2"] = self.distance2
        if self.angle is not None:
            params["angle"] = self.angle
        if self.body is not None:
            params["body"] = self.body
        return {"id": self.id, "type": "chamfer", "name": self.name, "suppressed": self.suppressed, "params": params}


@dataclass
class ShellFeature(Feature):
    type: str = "shell"
    thickness: float = 1.0
    faces: list = field(default_factory=list)
    body: str | None = None

    def validate(self) -> None:
        super().validate()
        if isinstance(self.thickness, bool) or not isinstance(self.thickness, (int, float)) or abs(float(self.thickness)) < 1e-6:
            raise ValidationError("Shell thickness must be nonzero.")
        if not isinstance(self.faces, list):
            raise ValidationError("faces must be a list.")

    def to_dict(self) -> dict:
        params = {"thickness": self.thickness, "faces": list(self.faces)}
        if self.body is not None:
            params["body"] = self.body
        return {"id": self.id, "type": "shell", "name": self.name, "suppressed": self.suppressed, "params": params}



@dataclass
class PatternFeature(Feature):
    """Feature-level linear (rectangular) or circular pattern (section 4.2)."""

    type: str = "pattern"
    pattern_type: str = "rectangular"
    source: str | None = None
    feature: str | None = None
    count_x: int = 2
    count_y: int = 1
    spacing_x: float = 10.0
    spacing_y: float = 10.0
    count: int = 2
    angle: float = 360.0
    axis_start: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    axis_end: list = field(default_factory=lambda: [0.0, 0.0, 1.0])
    operation: str = "new"

    def validate(self) -> None:
        super().validate()
        if self.pattern_type not in ("rectangular", "circular"):
            raise ValidationError(f"Unknown pattern type: {self.pattern_type!r}.")
        if self.operation not in BOOLEAN_OPERATIONS:
            raise ValidationError(f"operation must be one of {sorted(BOOLEAN_OPERATIONS)}.")
        if self.source is None and self.feature is None:
            raise ValidationError("Pattern needs a source body or feature id.")
        if self.pattern_type == "rectangular":
            for value, label in ((self.count_x, "countX"), (self.count_y, "countY")):
                if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 64:
                    raise ValidationError(f"{label} must be an integer from 1 to 64.")
            if self.count_x * self.count_y > 256:
                raise ValidationError("Pattern is limited to 256 instances.")
            _vector([self.spacing_x, self.spacing_y, 0.0], "pattern spacing")
        else:
            if isinstance(self.count, bool) or not isinstance(self.count, int) or not 2 <= self.count <= 256:
                raise ValidationError("count must be an integer from 2 to 256.")
            if not isinstance(self.angle, (int, float)) or isinstance(self.angle, bool) or not -1e7 <= float(self.angle) <= 1e7:
                raise ValidationError("pattern sweep angle must be finite.")
            _vector(self.axis_start, "pattern axisStart")
            _vector(self.axis_end, "pattern axisEnd")
            if self.axis_start == self.axis_end:
                raise ValidationError("Pattern axis must be nonzero.")

    def to_dict(self) -> dict:
        if self.pattern_type == "rectangular":
            params = {"type": "rectangular", "countX": self.count_x, "countY": self.count_y,
                      "spacingX": self.spacing_x, "spacingY": self.spacing_y}
        else:
            params = {"type": "circular", "count": self.count, "angle": self.angle,
                      "axisStart": list(self.axis_start), "axisEnd": list(self.axis_end)}
        params["operation"] = self.operation
        if self.source is not None:
            params["source"] = self.source
        if self.feature is not None:
            params["feature"] = self.feature
        return {"id": self.id, "type": "pattern", "name": self.name,
                "suppressed": self.suppressed, "params": params}


@dataclass
class MirrorFeature(Feature):
    """Feature-level mirror about a work plane or planar face (section 4.2)."""

    type: str = "mirror"
    source: str | None = None
    plane: str = "XY"
    origin: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    operation: str = "new"

    def validate(self) -> None:
        super().validate()
        if self.operation not in BOOLEAN_OPERATIONS:
            raise ValidationError(f"operation must be one of {sorted(BOOLEAN_OPERATIONS)}.")
        if self.source is None:
            raise ValidationError("Mirror needs a source body id.")
        _vector(self.origin, "mirror origin")
        if not isinstance(self.plane, str) or not self.plane:
            raise ValidationError("mirror plane must be a named plane, work plane id or face reference.")

    def to_dict(self) -> dict:
        params = {"plane": self.plane, "origin": list(self.origin), "operation": self.operation}
        if self.source is not None:
            params["source"] = self.source
        return {"id": self.id, "type": "mirror", "name": self.name,
                "suppressed": self.suppressed, "params": params}

def feature_from_dict(data: object) -> Feature:
    """Build a typed feature object from a legacy feature dict."""
    if isinstance(data, Feature):
        data.validate()
        return data
    if not isinstance(data, Mapping):
        raise ValidationError("Feature must be an object.")
    kind = str(data.get("type", "")).lower()
    params = data.get("params", {}) if isinstance(data.get("params"), Mapping) else {}
    base = {"id": data.get("id"), "name": data.get("name"),
            "suppressed": bool(data.get("suppressed", False))}
    if kind in ("extrude", "cut"):
        operation = params.get("operation", "cut" if kind == "cut" else "new")
        feature = ExtrudeFeature(
            **base, sketch=params.get("sketch"), profile=params.get("profile"),
            holes=list(params.get("holes", [])), vector=list(params.get("vector", [0, 0, 10])),
            distance=float(params.get("distance", params.get("vector", [0, 0, 10])[2] if isinstance(params.get("vector"), list) and len(params.get("vector", [])) >= 3 else 10.0)),
            distance2=params.get("distance2"), direction=str(params.get("direction", "one") or "one").lower(),
            taper=float(params.get("taper", 0)), operation=operation,
            origin=params.get("origin"), symmetric=bool(params.get("symmetric", False)),
            midplane=bool(params.get("midplane", False)), two_sided=bool(params.get("two_sided", params.get("two-sided", False))), extent=str(params.get("extent", "distance")), to_face=params.get("toFace", params.get("to_face")), to_vertex=params.get("toVertex", params.get("to_vertex")), target=params.get("target")
        )
    elif kind == "revolve":
        feature = RevolveFeature(
            **base, sketch=params.get("sketch"), profile=params.get("profile"),
            holes=list(params.get("holes", [])), angle=float(params.get("angle", 360)),
            axis_start=list(params.get("axisStart", [0, 0, 0])), axis_end=list(params.get("axisEnd", [0, 0, 1])),
            operation=params.get("operation", "new"),
            symmetric=bool(params.get("symmetric", False)),
        )
    elif kind == "hole":
        points = params.get("points", [])
        feature = HoleFeature(
            **base, points=[list(p) for p in points] if isinstance(points, list) else [],
            diameter=float(params.get("diameter", 1)), depth=float(params.get("depth", 1)),
            direction=list(params.get("direction", [0, 0, -1])), hole_type=str(params.get("type", "simple")),
            head_diameter=params.get("headDiameter"), head_depth=params.get("headDepth"),
            angle=float(params.get("angle", 90)), operation=params.get("operation", "cut"),
            sketch=params.get("sketch"), body=params.get("body"),
            through_all=bool(params.get("throughAll", params.get("through_all", params.get("through-all", False)))),
        )
    elif kind == "fillet":
        feature = FilletFeature(**base, radius=float(params.get("radius", 1)),
                                edges=list(params.get("edges", [])), body=params.get("body"))
    elif kind == "chamfer":
        feature = ChamferFeature(**base, distance=float(params.get("distance", 1)),
                                 distance2=params.get("distance2"), edges=list(params.get("edges", [])), body=params.get("body"),
                                 angle=(float(params["angle"]) if params.get("angle") is not None else None),
                                 mode=str(params.get("mode", "distance-distance")))
    elif kind == "shell":
        feature = ShellFeature(**base, thickness=float(params.get("thickness", 1)),
                               faces=list(params.get("faces", [])), body=params.get("body"))
    elif kind == "pattern":
        feature = PatternFeature(
            **base, pattern_type=str(params.get("type", "rectangular")),
            source=params.get("source"), feature=params.get("feature"),
            count_x=int(params.get("countX", 2)), count_y=int(params.get("countY", 1)),
            spacing_x=float(params.get("spacingX", 10)), spacing_y=float(params.get("spacingY", 10)),
            count=int(params.get("count", 2)), angle=float(params.get("angle", 360)),
            axis_start=list(params.get("axisStart", [0, 0, 0])),
            axis_end=list(params.get("axisEnd", [0, 0, 1])),
            operation=params.get("operation", "new"))
    elif kind == "mirror":
        feature = MirrorFeature(
            **base, source=params.get("source"), plane=str(params.get("plane", "XY")),
            origin=list(params.get("origin", [0, 0, 0])),
            operation=params.get("operation", "new"))
    else:
        feature = Feature(**base, type=kind, params=dict(params))
    feature.validate()
    return feature
