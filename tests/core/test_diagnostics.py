"""Sketch DOF + diagnostics (Sprint 1, sections 3.1 / 3.2)."""
from __future__ import annotations

from axion.core.sketch import diagnostics
from axion.core.sketch.solver import solve


def rectangle() -> dict:
    return {
        "id": "s1",
        "entities": [
            {"id": "l1", "type": "LINE", "points": [[0, 1], [10, 1]]},
            {"id": "l2", "type": "LINE", "points": [[10, 1], [10, 11]]},
            {"id": "l3", "type": "LINE", "points": [[10, 11], [0, 11]]},
            {"id": "l4", "type": "LINE", "points": [[0, 11], [0, 1]]},
        ],
    }


def test_under_constrained_when_dof_positive() -> None:
    result = solve(rectangle(), [{"id": "h", "type": "horizontal", "a": {"entity": "l1"}}], apply=False)
    d = diagnostics(result)
    assert d.converged and d.dof >= 1
    assert d.status == "under_constrained" and not d.fully_constrained
    assert d.has_conflicts is False


def test_fully_constrained_when_dof_zero() -> None:
    sketch = {"id": "s", "entities": [{"id": "l", "type": "LINE", "points": [[0, 0], [10, 0]]}]}
    cons = [
        {"id": "a", "type": "fixed", "a": {"entity": "l", "point": "start"}, "target": [0, 0]},
        {"id": "b", "type": "fixed", "a": {"entity": "l", "point": "end"}, "target": [10, 0]},
    ]
    result = solve(sketch, cons, apply=False)
    d = diagnostics(result)
    assert result.converged and result.degrees_of_freedom == 0
    assert d.dof == 0 and d.fully_constrained and d.status == "fully_constrained"


def test_conflicting_when_not_converged() -> None:
    sketch = {"id": "s", "entities": [{"id": "l", "type": "LINE", "points": [[0, 0], [10, 0]]}]}
    result = solve(sketch, [
        {"id": "d1", "type": "distance", "a": {"entity": "l", "point": "start"},
         "b": {"entity": "l", "point": "end"}, "value": 10},
        {"id": "d2", "type": "distance", "a": {"entity": "l", "point": "start"},
         "b": {"entity": "l", "point": "end"}, "value": 20},
    ], apply=False)
    d = diagnostics(result)
    assert d.status == "conflicting" and d.has_conflicts
    assert d.conflicting_constraints
    names = {c["id"] for c in d.conflicting_constraints}
    assert names & {"d1", "d2"}


def test_section_3_1_output_names_present() -> None:
    result = solve(rectangle(), [{"id": "h", "type": "horizontal", "a": {"entity": "l1"}}], apply=False)
    d = diagnostics(result)
    out = d.to_dict()
    for key in ("status", "dof", "solved_geometry", "conflicting_constraints", "redundant_constraints"):
        assert key in out
    assert isinstance(out["solved_geometry"], list)


def test_solved_geometry_override() -> None:
    result = solve(rectangle(), [], apply=False)
    d = diagnostics(result, solved_geometry=[{"id": "x"}])
    assert d.solved_geometry == [{"id": "x"}]
