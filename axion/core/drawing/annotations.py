"""Drawing annotations and manufacturing symbols.

Typed, serializable records preserving Axion's strong 2D drafting and
manufacturing annotations: dimensions + tolerances, GOST-style roughness,
numbered position callouts, leaders, MTEXT and hatches. Pure Python model;
rendering stays in the frontend, geometry rebuild in the kernel.

ISO 286 numeric limit deviations are modelled but computed tables remain in
``web/src/iso286.js``; this module does not re-derive them.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import ValidationError

ANNOTATION_TYPES = frozenset({
    "DIMENSION", "DIMALIGNED", "TEXT", "MTEXT", "LEADER", "TABLE",
    "ROUGHNESS", "TOLERANCE", "POSITION", "HATCH", "BALLOON", "ATTDEF", "ATTRIB",
})
ROUGHNESS_GRADES = (1.6, 3.2, 6.3, 12.5)
ROUGHNESS_VARIANTS = frozenset({"basic", "machining-allowance", "max", "surface-texture"})
MAX_TEXT_LENGTH = 16_384


def _num(value, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValidationError(f"{label} must be a finite number.")
    return float(value)


@dataclass
class Tolerance:
    """Dimensional tolerance; ISO 286 class like H7/g6 plus optional numeric limits."""
    fit_class: str | None = None
    upper: float | None = None
    lower: float | None = None
    numeric_deviations: bool = False

    def validate(self) -> None:
        if self.fit_class is not None and not isinstance(self.fit_class, str):
            raise ValidationError("fit class must be a string.")
        if self.upper is not None:
            _num(self.upper, "upper tolerance")
        if self.lower is not None:
            _num(self.lower, "lower tolerance")
        if self.upper is not None and self.lower is not None and self.lower > self.upper:
            raise ValidationError("lower tolerance must not exceed upper tolerance.")

    def to_dict(self) -> dict:
        data: dict = {"numericDeviations": self.numeric_deviations}
        if self.fit_class is not None:
            data["class"] = self.fit_class
        if self.upper is not None:
            data["upper"] = self.upper
        if self.lower is not None:
            data["lower"] = self.lower
        return data

    @classmethod
    def from_dict(cls, data: object) -> "Tolerance":
        if not isinstance(data, Mapping):
            raise ValidationError("tolerance must be an object.")
        tolerance = cls(fit_class=data.get("class"), upper=data.get("upper"), lower=data.get("lower"),
                        numeric_deviations=bool(data.get("numericDeviations", False)))
        tolerance.validate()
        return tolerance


@dataclass
class Annotation:
    id: str
    type: str
    layer: str | None = None
    position: list | None = None

    def validate(self) -> None:
        if not isinstance(self.id, str) or not self.id:
            raise ValidationError("annotation id must be a non-empty string.")
        if self.type not in ANNOTATION_TYPES:
            raise ValidationError(f"Unsupported annotation type: {self.type!r}.")
        if self.position is not None and (not isinstance(self.position, list) or len(self.position) < 2):
            raise ValidationError("position must be a 2D or 3D point.")

    def to_dict(self) -> dict:
        data = {"id": self.id, "type": self.type}
        if self.layer is not None:
            data["layer"] = self.layer
        if self.position is not None:
            data["position"] = list(self.position)
        return data


@dataclass
class DimensionAnnotation(Annotation):
    type: str = "DIMENSION"
    measurement: float | None = None
    text: str | None = None
    tolerance: Tolerance | None = None
    targets: list = field(default_factory=list)

    def validate(self) -> None:
        super().validate()
        if self.measurement is not None:
            _num(self.measurement, "measurement")
        if self.text is not None and (not isinstance(self.text, str) or len(self.text) > MAX_TEXT_LENGTH):
            raise ValidationError("dimension text is invalid.")
        if self.tolerance is not None:
            self.tolerance.validate()

    def to_dict(self) -> dict:
        data = super().to_dict()
        if self.measurement is not None:
            data["measurement"] = self.measurement
        if self.text is not None:
            data["text"] = self.text
        if self.tolerance is not None:
            data["tolerance"] = self.tolerance.to_dict()
        if self.targets:
            data["targets"] = list(self.targets)
        return data


@dataclass
class RoughnessAnnotation(Annotation):
    type: str = "ROUGHNESS"
    ra: float = 1.6
    variant: str = "basic"
    machining_allowance: float | None = None
    mirror: bool = False
    orient_normal: list | None = None

    def validate(self) -> None:
        super().validate()
        _num(self.ra, "Ra")
        if self.ra <= 0:
            raise ValidationError("Ra must be positive.")
        if self.variant not in ROUGHNESS_VARIANTS:
            raise ValidationError(f"Unsupported roughness variant: {self.variant!r}.")
        if self.machining_allowance is not None:
            _num(self.machining_allowance, "machining allowance")

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(ra=self.ra, variant=self.variant, mirror=self.mirror)
        if self.machining_allowance is not None:
            data["machiningAllowance"] = self.machining_allowance
        if self.orient_normal is not None:
            data["orientNormal"] = list(self.orient_normal)
        return data


@dataclass
class PositionCallout(Annotation):
    type: str = "POSITION"
    number: int = 1
    target: str | None = None
    shape: str = "circle"   # circle | shelf
    leader: str = "arrow"   # arrow | dot
    text: str | None = None

    def validate(self) -> None:
        super().validate()
        if isinstance(self.number, bool) or not isinstance(self.number, int) or self.number < 1:
            raise ValidationError("position number must be a positive integer.")
        if self.shape not in ("circle", "shelf"):
            raise ValidationError("position shape must be circle or shelf.")
        if self.leader not in ("arrow", "dot"):
            raise ValidationError("position leader must be arrow or dot.")

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(number=self.number, shape=self.shape, leader=self.leader)
        if self.target is not None:
            data["target"] = self.target
        if self.text is not None:
            data["text"] = self.text
        return data


@dataclass
class LeaderAnnotation(Annotation):
    type: str = "LEADER"
    points: list = field(default_factory=list)
    text: str | None = None
    target: str | None = None

    def validate(self) -> None:
        super().validate()
        if len(self.points) < 2:
            raise ValidationError("leader requires at least two points.")

    def to_dict(self) -> dict:
        data = super().to_dict()
        data["points"] = [list(p) for p in self.points]
        if self.text is not None:
            data["text"] = self.text
        if self.target is not None:
            data["target"] = self.target
        return data


@dataclass
class MTextAnnotation(Annotation):
    type: str = "MTEXT"
    text: str = ""
    height: float = 1.0
    width: float | None = None
    columns: int = 1

    def validate(self) -> None:
        super().validate()
        if not isinstance(self.text, str) or len(self.text) > MAX_TEXT_LENGTH:
            raise ValidationError("MTEXT content is invalid.")
        _num(self.height, "text height")
        if self.height <= 0:
            raise ValidationError("text height must be positive.")
        if isinstance(self.columns, bool) or not isinstance(self.columns, int) or self.columns < 1:
            raise ValidationError("columns must be a positive integer.")

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(text=self.text, height=self.height, columns=self.columns)
        if self.width is not None:
            data["width"] = self.width
        return data


@dataclass
class HatchAnnotation(Annotation):
    type: str = "HATCH"
    pattern: str = "ANSI31"
    spacing: float = 1.0
    angle: float = 0.0
    boundary: list = field(default_factory=list)
    islands: list = field(default_factory=list)

    def validate(self) -> None:
        super().validate()
        _num(self.spacing, "spacing"); _num(self.angle, "angle")
        if self.spacing <= 0:
            raise ValidationError("hatch spacing must be positive.")

    def to_dict(self) -> dict:
        data = super().to_dict()
        data.update(pattern=self.pattern, spacing=self.spacing, angle=self.angle,
                    boundary=[list(p) for p in self.boundary], islands=self.islands)
        return data


def annotation_from_dict(data: object) -> Annotation:
    """Build a typed annotation from a mapping."""
    if not isinstance(data, Mapping):
        raise ValidationError("annotation must be an object.")
    kind = str(data.get("type", "")).upper()
    base = {"id": data.get("id"), "layer": data.get("layer"), "position": data.get("position")}
    if kind in ("DIMENSION", "DIMALIGNED"):
        ann = DimensionAnnotation(**base, type=kind, measurement=data.get("measurement"), text=data.get("text"),
                                  tolerance=Tolerance.from_dict(data["tolerance"]) if isinstance(data.get("tolerance"), Mapping) else None,
                                  targets=list(data.get("targets", [])))
    elif kind == "ROUGHNESS":
        ann = RoughnessAnnotation(**base, ra=float(data.get("ra", data.get("Ra", 1.6))),
                                  variant=str(data.get("variant", "basic")), machining_allowance=data.get("machiningAllowance"),
                                  mirror=bool(data.get("mirror", False)), orient_normal=data.get("orientNormal"))
    elif kind == "POSITION":
        ann = PositionCallout(**base, number=int(data.get("number", 1)), target=data.get("target"),
                              shape=str(data.get("shape", "circle")), leader=str(data.get("leader", "arrow")), text=data.get("text"))
    elif kind == "LEADER":
        ann = LeaderAnnotation(**base, points=[list(p) for p in data.get("points", [])], text=data.get("text"), target=data.get("target"))
    elif kind == "MTEXT":
        ann = MTextAnnotation(**base, text=str(data.get("text", "")), height=float(data.get("height", 1.0)),
                              width=data.get("width"), columns=int(data.get("columns", 1)))
    elif kind == "HATCH":
        ann = HatchAnnotation(**base, pattern=str(data.get("pattern", "ANSI31")), spacing=float(data.get("spacing", 1.0)),
                              angle=float(data.get("angle", 0.0)), boundary=[list(p) for p in data.get("points", data.get("boundary", []))],
                              islands=list(data.get("islands", [])))
    else:
        ann = Annotation(**base, type=kind or "TEXT")
    ann.validate()
    return ann
