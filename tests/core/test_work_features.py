"""Work features: construction planes and axes, pure-Python frame math."""
from __future__ import annotations

import math

import pytest

from axion.core import ValidationError
from axion.core.part import (
    CENTER_POINT,
    ORIGIN_AXES,
    ORIGIN_PLANES,
    WorkAxis,
    WorkAxisFeature,
    WorkPlane,
    WorkPlaneFeature,
    explicit_frame,
    origin_frames,
    plane_from_face,
)


def close(a, b, eps=1e-9):
    assert len(a) == len(b)
    assert all(abs(x - y) < eps for x, y in zip(a, b, strict=False)), (a, b)


def test_origin_planes_have_correct_normals() -> None:
    close(ORIGIN_PLANES["xy"]["normal"], [0, 0, 1])
    close(ORIGIN_PLANES["xz"]["normal"], [0, 1, 0])   # XZ -> +Y
    close(ORIGIN_PLANES["yz"]["normal"], [1, 0, 0])   # YZ -> +X


def test_origin_axes_and_center() -> None:
    assert [a["id"] for a in ORIGIN_AXES] == ["x", "y", "z"]
    close(ORIGIN_AXES[0]["direction"], [1, 0, 0])
    close(ORIGIN_AXES[2]["direction"], [0, 0, 1])
    assert CENTER_POINT["origin"] == [0, 0, 0]


def test_explicit_frame_orthonormalizes_and_is_right_handed() -> None:
    frame = explicit_frame({"origin": [1, 2, 3], "x": [1, 0, 0], "y": [1, 1, 0]})
    close(frame.x, [1, 0, 0])
    close(frame.y, [0, 1, 0])  # re-orthonormalized against x
    close(frame.normal, [0, 0, 1])
    # normal == x cross y
    nx, ny, nz = frame.x, frame.y, frame.normal
    assert abs(nx[1] * ny[2] - nx[2] * ny[1] - nz[0]) < 1e-9


def test_origin_frame_shorthand_and_reversed() -> None:
    assert explicit_frame({"type": "xy"}).normal == [0, 0, 1]
    assert explicit_frame({"type": "xz"}).normal == [0, 1, 0]
    rev = explicit_frame({"type": "xy", "reversed": True})
    close(rev.y, [0, -1, 0]); close(rev.normal, [0, 0, -1])


def test_plane_map_and_inverse() -> None:
    frame = explicit_frame({"type": "xy", "origin": [10, 0, 0]})
    close(frame.map_point([1, 2]), [11, 2, 0])
    close(frame.inverse_point([11, 2, 0]), [1, 2, 0])


def test_plane_from_face() -> None:
    plane = plane_from_face([0, 0, 5], [0, 0, 2], [1, 0, 0])
    close(plane.origin, [0, 0, 5]); close(plane.normal, [0, 0, 1]); close(plane.x, [1, 0, 0])
    with pytest.raises(ValidationError, match="nonzero"):
        plane_from_face([0, 0, 0], [0, 0, 0])


def test_work_axis() -> None:
    axis = WorkAxis(id="a", origin=[0, 0, 0], direction=[0, 2, 0])
    axis.validate(); close(axis.unit_direction(), [0, 1, 0])
    with pytest.raises(ValidationError, match="nonzero"):
        WorkAxis(id="a", direction=[0, 0, 0]).validate()


def test_origin_frames() -> None:
    frames = origin_frames([5, 0, 0])
    assert len(frames["planes"]) == 3 and len(frames["axes"]) == 3
    assert frames["center"]["origin"] == [5, 0, 0]


def test_work_feature_objects_round_trip() -> None:
    plane_feature = WorkPlaneFeature(id="wp1", plane={"type": "xy", "origin": [0, 0, 5]})
    plane_feature.validate(); data = plane_feature.to_dict()
    assert data["type"] == "workplane"
    axis_feature = WorkAxisFeature(id="wa1", origin=[0, 0, 0], direction=[1, 0, 0])
    axis_feature.validate(); assert axis_feature.to_dict()["type"] == "workaxis"
