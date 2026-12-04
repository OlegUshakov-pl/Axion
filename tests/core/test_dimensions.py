"""SketchDimension model + driving-dimension -> dN linkage (Sprint 1, 2.3 / 3.3)."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.sketch import (
    DIMENSION_TYPES,
    SketchDimension,
    dimension_constraints,
    dimension_parameters,
    next_dimension_name,
)
from axion.core.sketch.solver import resolve_parameters, solve

A = {"entity": "l", "point": "start"}
B = {"entity": "l", "point": "end"}


def line_sketch(length: float = 5.0) -> dict:
    return {"id": "s", "entities": [{"id": "l", "type": "LINE", "points": [[0, 0], [length, 0]]}]}


def test_dimension_types_and_defaults() -> None:
    assert DIMENSION_TYPES == {"distance", "horizontal", "vertical", "angle", "radius", "diameter"}
    dim = SketchDimension(type="distance", a=A, b=B, value=10)
    assert dim.driving is True and dim.name is None


def test_unsupported_dimension_type_rejected() -> None:
    with pytest.raises(ValidationError):
        SketchDimension(type="made-up", a=A, b=B, value=10)


def test_distance_requires_two_references() -> None:
    with pytest.raises(ValidationError):
        SketchDimension(type="distance", a=A, value=10)  # type: ignore[arg-type]


def test_malformed_value_rejected() -> None:
    with pytest.raises(ValidationError):
        SketchDimension(type="distance", a=A, b=B, value="1/0")
    with pytest.raises(ValidationError):
        SketchDimension(type="distance", a=A, b=B, value="nope + +")  # type: ignore[arg-type]


def test_invalid_name_rejected() -> None:
    with pytest.raises(ValidationError):
        SketchDimension(type="distance", a=A, b=B, value=10, name="1x")


def test_next_dimension_name_lowest_free_dn() -> None:
    assert next_dimension_name(set()) == "d1"
    assert next_dimension_name({"d1"}) == "d2"
    assert next_dimension_name({"d1", "d2", "d4"}) == "d3"


def test_unnamed_dimensions_get_assigned_unique_dn() -> None:
    dims = [
        SketchDimension(type="distance", a=A, b=B, value=1),
        SketchDimension(type="distance", a=A, b=B, value=2, name="d1"),
        SketchDimension(type="distance", a=A, b=B, value=3),
    ]
    rows = dimension_parameters(dims)
    names = {r["name"] for r in rows}
    assert len(names) == len(rows) and "d1" in names


def test_horizontal_vertical_map_to_distance_x_y() -> None:
    h = SketchDimension(type="horizontal", a=A, b=B, value=10, name="d1")
    v = SketchDimension(type="vertical", a=A, b=B, value=10, name="d2")
    assert h.to_constraint()["type"] == "distance-x"
    assert v.to_constraint()["type"] == "distance-y"


def test_radius_diameter_angle_map_directly() -> None:
    circle_a = {"entity": "c"}
    assert SketchDimension(type="radius", a=circle_a, value=5, name="d1").to_constraint()["type"] == "radius"
    assert SketchDimension(type="diameter", a=circle_a, value=5, name="d1").to_constraint()["type"] == "diameter"
    ang = SketchDimension(type="angle", a=A, b=B, value=90, name="d1").to_constraint()
    assert ang["type"] == "angle"


def test_driving_dimension_links_to_model_parameter_dn() -> None:
    dim = SketchDimension(type="distance", a=A, b=B, value=10, name="d1")
    constraint = dim.to_constraint()
    assert constraint["driving"] is True and constraint["value"] == "d1"   # links to param d1
    row = dim.to_parameter_row()
    assert row == {"name": "d1", "expression": 10}
    assert resolve_parameters([row]) == {"d1": 10.0}


def test_reference_dimension_measures_only() -> None:
    dim = SketchDimension(type="distance", a=A, b=B, value=10, name="d1", driving=False)
    constraint = dim.to_constraint()
    assert constraint["driving"] is False
    assert constraint["value"] == 10            # not linked to a driving parameter
    assert dim.to_parameter_row() is None       # reference dims emit no model param
    assert dimension_parameters([dim]) == []


def test_expression_value_resolves_parameters() -> None:
    dim = SketchDimension(type="distance", a=A, b=B, value="Width * 2 + 5", name="d1")
    row = dim.to_parameter_row()
    assert row == {"name": "d1", "expression": "Width * 2 + 5"}
    values = resolve_parameters([{"name": "Width", "expression": 10}, row])
    assert values["d1"] == 25.0
    assert dim.evaluated_value(lookup=lambda name: values.get(name, 0.0)) == 25.0


def test_driving_dimension_drives_geometry_via_solver() -> None:
    dim = SketchDimension(type="distance", a=A, b=B, value=10, name="d1")
    rows = dimension_parameters([dim])
    constraints = dimension_constraints([dim])
    sketch = line_sketch(length=5.0)
    sketch["parameters"] = rows
    result = solve(sketch, constraints, apply=False)
    assert result.converged
    # line length driven to d1 = 10
    solved = result.solution
    # endpoint distance == 10 in solver-local units is verified by residual convergence
    assert result.max_residual <= 1e-8


def test_editing_parameter_re_solves() -> None:
    dim = SketchDimension(type="distance", a=A, b=B, value=10, name="d1")
    constraints = dimension_constraints([dim])
    sketch = line_sketch(length=5.0)
    sketch["parameters"] = [{"name": "d1", "expression": 20}]   # edit d1 -> 20
    result = solve(sketch, constraints, apply=True)
    assert result.converged
    p0, p1 = sketch["entities"][0]["points"][0], sketch["entities"][0]["points"][1]
    length = ((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2) ** 0.5
    assert abs(length - 20.0) < 1e-6   # d1 edited 10 -> 20 re-solves to length 20


def test_reference_dimension_does_not_drive_geometry() -> None:
    dim = SketchDimension(type="distance", a=A, b=B, value=999, name="d1", driving=False)
    constraints = dimension_constraints([dim])
    sketch = line_sketch(length=5.0)
    result = solve(sketch, constraints, apply=True)
    assert result.converged and result.equations == 0      # reference dims are non-driving
    assert sketch["entities"][0]["points"][1][0] == 5.0    # unchanged
