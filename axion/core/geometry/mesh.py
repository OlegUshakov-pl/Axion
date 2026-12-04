"""Display mesh abstraction (Sprint 2, section 4.1).

A tessellated display mesh. This is *not* authoritative geometry; B-rep
(``brep.py``) is. Cached per feature for the viewport. Kernel-optional: meshes
can exist without CadQuery/OCCT.
"""
from __future__ import annotations

from dataclasses import dataclass, field

Point3 = tuple[float, float, float]


@dataclass
class Mesh:
    """Triangulated display mesh (vertices + triangle face indices + edges)."""

    vertices: list[Point3] = field(default_factory=list)
    faces: list[list[int]] = field(default_factory=list)     # triangle index triples
    edges: list[list[Point3]] = field(default_factory=list)  # edge polylines
    id: str | None = None

    def is_empty(self) -> bool:
        return not self.vertices

    def triangle_count(self) -> int:
        return len(self.faces)

    def vertex_count(self) -> int:
        return len(self.vertices)

    def bbox(self) -> tuple[Point3, Point3] | None:
        if not self.vertices:
            return None
        xs = [v[0] for v in self.vertices]; ys = [v[1] for v in self.vertices]; zs = [v[2] for v in self.vertices]
        return ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "vertices": [list(v) for v in self.vertices],
            "faces": [list(f) for f in self.faces],
            "edges": [[list(p) for p in edge] for edge in self.edges],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Mesh":
        return cls(
            id=data.get("id"),
            vertices=[tuple(map(float, v)) for v in data.get("vertices", [])],  # type: ignore[misc]
            faces=[list(map(int, f)) for f in data.get("faces", [])],
            edges=[[tuple(map(float, p)) for p in edge] for edge in data.get("edges", [])],  # type: ignore[misc]
        )
