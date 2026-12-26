"""Drawing views: orthographic/section projections with OCCT HLR.

A :class:`DrawingView` is a serializable record. ``section_view`` produces a
real planar section through native B-rep bodies (OCCT). ``hlr_project`` runs
OCCT hidden-line removal (``HLRBRep_Algo`` / ``HLRBRep_HLRToShape``) and
returns projected visible and hidden edge polylines. Both require the optional
kernel and degrade honestly; pure metadata works without it.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import KernelError, KernelUnavailable, ValidationError

VIEW_TYPES = frozenset({
    "orthographic", "iso", "section", "auxiliary", "detail", "projection",
})
# Standard orthographic directions (unit vectors pointing from the object toward the viewer).
DIRECTIONS = {
    "top": [0.0, 0.0, 1.0], "bottom": [0.0, 0.0, -1.0],
    "front": [0.0, -1.0, 0.0], "back": [0.0, 1.0, 0.0],
    "right": [1.0, 0.0, 0.0], "left": [-1.0, 0.0, 0.0],
    "iso": [1.0, 1.0, 1.0],
}


def _norm(v):
    length = math.sqrt(sum(float(x) * float(x) for x in v))
    if length < 1e-12:
        raise ValidationError("Direction must be nonzero.")
    return [float(x) / length for x in v]


@dataclass
class DrawingView:
    id: str
    name: str = ""
    type: str = "orthographic"
    direction: list = field(default_factory=lambda: [0.0, 0.0, 1.0])
    origin: list = field(default_factory=lambda: [0.0, 0.0, 0.0])
    scale: float = 1.0
    sheet: str | None = None
    hidden_lines: bool = False
    source_bodies: list = field(default_factory=list)
    section_origin: list | None = None
    section_normal: list | None = None

    def validate(self) -> None:
        if not isinstance(self.id, str) or not self.id:
            raise ValidationError("view id must be a non-empty string.")
        if self.type not in VIEW_TYPES:
            raise ValidationError(f"Unsupported view type: {self.type!r}.")
        _norm(self.direction); _vec3(self.origin, "origin")
        if isinstance(self.scale, bool) or not isinstance(self.scale, (int, float)) or not math.isfinite(float(self.scale)) or self.scale <= 0:
            raise ValidationError("view scale must be positive.")
        if self.type == "section":
            if self.section_origin is None or self.section_normal is None:
                raise ValidationError("Section views require section_origin and section_normal.")
            _vec3(self.section_origin, "section_origin"); _norm(self.section_normal)

    def to_dict(self) -> dict:
        data = {"id": self.id, "name": self.name, "type": self.type, "direction": list(self.direction),
                "origin": list(self.origin), "scale": self.scale, "hiddenLines": self.hidden_lines,
                "sourceBodies": list(self.source_bodies)}
        if self.sheet is not None:
            data["sheet"] = self.sheet
        if self.section_origin is not None:
            data["sectionOrigin"] = list(self.section_origin)
        if self.section_normal is not None:
            data["sectionNormal"] = list(self.section_normal)
        return data

    @classmethod
    def from_dict(cls, data: object) -> "DrawingView":
        if not isinstance(data, Mapping):
            raise ValidationError("Drawing view must be an object.")
        view = cls(id=str(data.get("id", "")), name=str(data.get("name", "")),
                   type=str(data.get("type", "orthographic")), direction=list(data.get("direction", [0, 0, 1])),
                   origin=list(data.get("origin", [0, 0, 0])), scale=float(data.get("scale", 1.0)),
                   sheet=data.get("sheet"), hidden_lines=bool(data.get("hiddenLines", data.get("hidden_lines", False))),
                   source_bodies=list(data.get("sourceBodies", data.get("source_bodies", []))),
                   section_origin=data.get("sectionOrigin", data.get("section_origin")),
                   section_normal=data.get("sectionNormal", data.get("section_normal")))
        view.validate()
        return view


def _vec3(value, label):
    if not isinstance(value, list) or len(value) < 3:
        raise ValidationError(f"{label} must be a 3-vector.")
    try:
        result = [float(value[0]), float(value[1]), float(value[2])]
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{label} must contain numbers.") from error
    if any(not math.isfinite(v) for v in result):
        raise ValidationError(f"{label} must be finite.")
    return result


def _read_solids(solids: list):
    from axion.core import kernel

    if not kernel.available():
        raise KernelUnavailable("Optional OpenCascade engine is not installed.")
    from axion.core.kernel import geometry as kmod
    shapes = []
    for solid in solids:
        if not isinstance(solid, Mapping) or solid.get("provider") != "OCCT":
            raise KernelError("Drawing views require native OCCT B-rep bodies.")
        shapes.append(kmod.checked(kmod.read_shape(dict(solid))))
    if not shapes:
        raise KernelError("No native bodies to project.")
    return shapes


def _edge_polyline(edge, samples: int = 24):
    pts = []
    try:
        n = max(2, samples)
        for i in range(n + 1):
            p = edge.positionAt(i / n)
            pts.append([p.x, p.y, p.z])
    except Exception:
        try:
            start = edge.startPoint(); end = edge.endPoint()
            pts = [[start.x, start.y, start.z], [end.x, end.y, end.z]]
        except Exception:
            return []
    return pts


def _projected(points, direction, origin, up):
    # Build a 2D basis in the projection plane.
    d = _norm(direction)
    up = up or ([0, 0, 1] if abs(d[2]) < 0.9 else [1, 0, 0])
    u = _norm([up[1] * d[2] - up[2] * d[1], up[2] * d[0] - up[0] * d[2], up[0] * d[1] - up[1] * d[0]])
    v = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
    out = []
    for p in points:
        w = [p[0] - origin[0], p[1] - origin[1], p[2] - origin[2]]
        out.append([w[0] * u[0] + w[1] * u[1] + w[2] * u[2], w[0] * v[0] + w[1] * v[1] + w[2] * v[2]])
    return out


def hlr_project(solids: list, direction="top", origin=None, hidden: bool = True, samples: int = 24) -> dict:
    """OCCT hidden-line removal; returns projected visible/hidden polylines."""
    shapes = _read_solids(solids)
    import cadquery as cq
    from OCP.HLRBRep import HLRBRep_Algo, HLRBRep_HLRToShape
    from OCP.HLRAlgo import HLRAlgo_Projector
    from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt

    if isinstance(direction, str):
        if direction not in DIRECTIONS:
            raise KernelError(f"Unsupported view direction: {direction!r}.")
        dir_vec = DIRECTIONS[direction]
    else:
        dir_vec = _norm(list(direction))
    origin = origin or [0, 0, 0]

    algo = HLRBRep_Algo()
    for shape in shapes:
        algo.Add(shape.wrapped)
    projector = HLRAlgo_Projector(gp_Ax2(gp_Pnt(*[float(v) for v in origin]), gp_Dir(*[float(v) for v in dir_vec])))
    algo.Projector(projector)
    algo.Update()
    algo.Hide()
    hlr = HLRBRep_HLRToShape(algo)

    def collect(shape_obj):
        if shape_obj is None or shape_obj.IsNull():
            return []
        cast = cq.Shape.cast(shape_obj)
        return [_projected(_edge_polyline(edge, samples), dir_vec, origin, None) for edge in cast.Edges()]

    visible = []
    for compound in (hlr.VCompound(), hlr.OutLineVCompound(), hlr.Rg1LineVCompound()):
        visible.extend(collect(compound))
    hidden_polylines = collect(hlr.HCompound()) + collect(hlr.OutLineHCompound()) if hidden else []

    return {"direction": dir_vec, "origin": list(origin),
            "visible": visible, "hidden": hidden_polylines,
            "visibleEdgeCount": len(visible), "hiddenEdgeCount": len(hidden_polylines)}


def section_view(solids: list, origin, normal, tolerance: float = 0.1) -> dict:
    """Real planar section through native B-rep bodies via OCCT."""
    from axion.core import kernel

    return kernel.section(_SolidsWrapper(solids), list(origin), list(normal), tolerance)


class _SolidsWrapper:
    """Minimal document-like wrapper exposing native bodies for kernel.section."""
    document_type = "assembly"
    uuid = "view-section"
    name = "section"
    bodies: list = []
    entities: list

    def __init__(self, solids):
        self.entities = [{"id": str(index), "solid": dict(solid)}
                         for index, solid in enumerate(solids) if isinstance(solid, Mapping)]
