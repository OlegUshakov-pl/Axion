"""SketchPlane (2.1) + ProjectedEntity (2.1 / 3.5)."""
from __future__ import annotations

import math

import pytest

from axion.core import ValidationError
from axion.core.sketch import PLANE_TYPES, PROJECTED_KINDS, ProjectedEntity, SketchPlane


def _unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def test_origin_planes() -> None:
    assert SketchPlane.origin_xy().normal == (0.0, 0.0, 1.0)
    assert SketchPlane.origin_yz().normal == (1.0, 0.0, 0.0)
    assert SketchPlane.origin_xz().normal == (0.0, -1.0, 0.0)
    assert SketchPlane.origin_xy().x_axis == (1.0, 0.0, 0.0)
    assert set(PLANE_TYPES) == {"origin_xy", "origin_yz", "origin_xz", "work_plane", "planar_face"}


def test_orthonormal_right_handed() -> None:
    p = SketchPlane.from_face(origin=(1, 2, 3), normal=(0, 0, 2), x_axis=(1, 1, 0), source_ref="f1:face3")
    assert _unit(p.normal) == (0.0, 0.0, 1.0)
    # x perpendicular to normal, unit; y = normal x x; right-handed
    nx = p.x_axis[0] * p.normal[0] + p.x_axis[1] * p.normal[1] + p.x_axis[2] * p.normal[2]
    assert abs(nx) < 1e-9
    assert math.hypot(*p.x_axis) == pytest.approx(1.0)
    assert math.hypot(*p.y_axis) == pytest.approx(1.0)
    assert p.type == "planar_face" and p.source_ref == "f1:face3"


def test_from_face_sketch_on_face() -> None:
    p = SketchPlane.from_face(origin=(5, 5, 0), normal=(0, 0, 1))
    assert p.type == "planar_face" and p.origin == (5.0, 5.0, 0.0)
    # project a 3D point to local 2D and back
    assert p.project((5, 5, 0)) == (0.0, 0.0)
    assert p.project((7, 8, 0)) == (2.0, 3.0)
    assert p.to_3d((2, 3)) == (7.0, 8.0, 0.0)


def test_degenerate_normal_rejected() -> None:
    with pytest.raises(ValidationError):
        SketchPlane(normal=(0, 0, 0))
    with pytest.raises(ValidationError):
        SketchPlane.from_face(origin=(0, 0, 0), normal=(0, 0, 0))


def test_unknown_plane_type_rejected() -> None:
    with pytest.raises(ValidationError):
        SketchPlane(type="cylinder")


def test_plane_round_trip() -> None:
    p = SketchPlane.from_face(origin=(1, 2, 3), normal=(0, 1, 0), source_ref="x:y", )
    q = SketchPlane.from_dict(p.to_dict())
    assert q.to_dict() == p.to_dict()


def test_origin_planes_document_json_round_trip() -> None:
    """Section 7: origin planes round-trip in document.json (type/origin/normal/x_axis/y_axis)."""
    for factory, expected in (
        (SketchPlane.origin_xy, {'type': 'origin_xy', 'normal': (0.0, 0.0, 1.0),
                                 'x_axis': (1.0, 0.0, 0.0), 'y_axis': (0.0, 1.0, 0.0)}),
        (SketchPlane.origin_yz, {'type': 'origin_yz', 'normal': (1.0, 0.0, 0.0),
                                 'x_axis': (0.0, 1.0, 0.0), 'y_axis': (0.0, 0.0, 1.0)}),
        (SketchPlane.origin_xz, {'type': 'origin_xz', 'normal': (0.0, -1.0, 0.0),
                                 'x_axis': (1.0, 0.0, 0.0), 'y_axis': (-0.0, 0.0, 1.0)}),
    ):
        p = factory()
        d = p.to_dict()
        assert d['type'] == expected['type']
        assert tuple(d['normal']) == expected['normal']
        assert tuple(d['x_axis']) == expected['x_axis']
        assert tuple(d['y_axis']) == expected['y_axis']
        assert d['origin'] == [0.0, 0.0, 0.0]
        q = SketchPlane.from_dict(d)
        assert q.to_dict() == d


def test_projected_entity_defaults_and_round_trip() -> None:
    proj = ProjectedEntity(source_ref="f1:edge3", kind="edge", associative=True)
    assert proj.ok and proj.associative and not proj.is_profile
    assert proj.construction is True            # projection is reference, not profile
    assert "edge" in PROJECTED_KINDS
    q = ProjectedEntity.from_dict(proj.to_dict())
    assert q.to_dict() == proj.to_dict()


def test_projected_associative_flag_and_broken_status() -> None:
    proj = ProjectedEntity(source_ref="f1:face1", kind="face", associative=False)
    assert proj.associative is False
    proj.mark_broken("face_not_found")
    assert proj.status == "broken" and proj.reason == "face_not_found" and not proj.ok
    proj.mark_ok(geometry=[[0, 0], [1, 0]])
    assert proj.ok and proj.reason is None and proj.geometry == [[0, 0], [1, 0]]


def test_projected_requires_source_ref_and_known_kind() -> None:
    with pytest.raises(ValidationError):
        ProjectedEntity(source_ref="", kind="edge")
    with pytest.raises(ValidationError):
        ProjectedEntity(source_ref="x", kind="nope")
