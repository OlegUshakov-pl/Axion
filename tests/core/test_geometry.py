"""axion.core.geometry: real interfaces, not docstring-only (Sprint 2, 4.1)."""
from __future__ import annotations

from axion.core.geometry import BRepBody, Mesh, RebuildBody


def test_mesh_concrete() -> None:
    m = Mesh(vertices=[(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)], faces=[[0, 1, 2], [1, 3, 2]], id="x")
    assert m.vertex_count() == 4 and m.triangle_count() == 2 and not m.is_empty()
    assert m.bbox() == ((0.0, 0.0, 0.0), (1.0, 1.0, 0.0))
    round = Mesh.from_dict(m.to_dict())
    assert round.to_dict() == m.to_dict()


def test_mesh_empty_bbox() -> None:
    assert Mesh().is_empty() and Mesh().bbox() is None


def test_brep_protocol_runtime_checkable() -> None:
    assert isinstance(BRepBody, type) or hasattr(BRepBody, "_is_runtime_protocol")
    # a minimal structural implementor satisfies the protocol
    class _Body:
        kind = "solid"; is_solid = True; volume = 1.0; surface_area = 6.0
        def bbox(self): return ((0, 0, 0), (1, 1, 1))
        def mesh(self, tolerance=0.1): return Mesh()
        def to_stream(self): return b""
    assert isinstance(_Body(), BRepBody)
    assert not isinstance(object(), BRepBody)


def test_rebuild_body_protocol() -> None:
    class _RB:
        id = "b"; name = "body"; brep = None; mesh = Mesh(); feature_id = "f1"
    assert isinstance(_RB(), RebuildBody)
