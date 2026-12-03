"""Sketch entity model and constraint validation."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.sketch import Sketch, SketchEntity
from axion.core.sketch.solver import CONSTRAINT_TYPES, solve, validate_constraints


def test_line_and_circle_entities_round_trip() -> None:
    line = SketchEntity.from_dict({"id": "l1", "type": "LINE", "points": [[0, 0], [10, 0]]})
    circle = SketchEntity.from_dict({"id": "c1", "type": "CIRCLE", "center": [0, 0], "radius": 5})
    assert line.to_dict()["points"] == [[0, 0], [10, 0]]
    assert circle.radius == 5
    assert circle.to_dict()["type"] == "CIRCLE"


def test_construction_entities_are_excluded_from_profiles() -> None:
    sketch = Sketch.from_dict({
        "id": "s1", "plane": {"type": "xy"},
        "entities": [
            {"id": "a", "type": "LINE", "points": [[0, 0], [1, 0]]},
            {"id": "b", "type": "LINE", "points": [[0, 0], [0, 1]], "construction": True},
        ],
    })
    assert [entity.id for entity in sketch.profile_entities] == ["a"]


@pytest.mark.parametrize("entity", [
    {"id": "", "type": "LINE", "points": [[0, 0], [1, 0]]},
    {"id": "x", "type": "NOPE"},
    {"id": "x", "type": "CIRCLE", "center": [0, 0], "radius": 0},
    {"id": "x", "type": "LINE", "points": [[0, 0]]},
])
def test_invalid_entities_rejected(entity) -> None:
    with pytest.raises(ValidationError):
        SketchEntity.from_dict(entity)


def test_sketch_plane_validation() -> None:
    with pytest.raises(ValidationError, match="plane type"):
        Sketch.from_dict({"id": "s", "plane": {"type": "nowhere"}})


def test_constraint_validation_and_solver_interface() -> None:
    assert "coincident" in CONSTRAINT_TYPES and "distance" in CONSTRAINT_TYPES
    with pytest.raises(ValidationError, match="Unsupported constraint type"):
        validate_constraints([{"id": "c", "type": "made-up", "a": {"entity": "x"}}], entity_ids={"x"})
    with pytest.raises(ValidationError, match="constraints must be a list"):
        validate_constraints({"type": "horizontal"})
    result = solve(
        {"id": "s", "entities": [{"id": "l", "type": "LINE", "points": [[0, 0], [1, 0]]}]},
        [{"id": "h", "type": "horizontal", "a": {"entity": "l"}}],
    )
    assert result.converged

