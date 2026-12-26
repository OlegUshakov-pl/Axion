"""Pure-Python bounded planar constraint solver."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.sketch.solver import (
    CONSTRAINT_TYPES,
    evaluate,
    identifier,
    resolve_parameters,
    solve,
    validate_constraints,
)


def test_safe_expression_evaluation() -> None:
    assert evaluate("1+2*3") == 7
    assert evaluate("(1+2)*3") == 9
    assert evaluate("2^3") == 8
    assert evaluate("sqrt(16)") == 4
    assert evaluate("hypot(3,4)") == 5
    assert evaluate("atan2(1,1)") == pytest.approx(0.7853981633974483)
    assert evaluate("w * 2", lookup=lambda name: 5 if name == "w" else 0) == 10
    assert evaluate("pi") == pytest.approx(3.141592653589793)


@pytest.mark.parametrize("bad", [
    "__import__('os')", "eval(1)", "unknownfn(1)", "1 +", "(1", "1)",
    "1;1", "a.b", "1e999999",
])
def test_unsafe_or_invalid_expressions_rejected(bad: str) -> None:
    with pytest.raises(ValidationError):
        evaluate(bad, lookup=lambda name: 0)


@pytest.mark.parametrize("bad", [
    "1/0",            # ZeroDivisionError -> ValidationError
    "0^-1",           # ZeroDivisionError -> ValidationError
    "2^99999",        # OverflowError -> ValidationError
    "pow(0,-1)",      # pow ZeroDivisionError -> ValidationError
    "pow(2,99999)",   # pow OverflowError -> ValidationError
    "sqrt(-1)",       # ValueError -> ValidationError
])
def test_arithmetic_domain_errors_raise_validation_error(bad: str) -> None:
    # Contract: evaluate() only ever raises ValidationError, never raw
    # ZeroDivisionError / OverflowError / ValueError.
    with pytest.raises(ValidationError):
        evaluate(bad, lookup=lambda name: 0)


def test_parameter_resolution_with_cycle_detection() -> None:
    values = resolve_parameters([{"name": "w", "expression": 60}, {"name": "h", "expression": "w * 0.6"}])
    assert values == {"w": 60.0, "h": 36.0}
    assert identifier("w_1") and not identifier("1x") and not identifier("constructor")
    with pytest.raises(ValidationError, match="cycle"):
        resolve_parameters([{"name": "a", "expression": "b"}, {"name": "b", "expression": "a"}])
    with pytest.raises(ValidationError, match="Unknown parameter"):
        resolve_parameters([{"name": "a", "expression": "nope"}])
    with pytest.raises(ValidationError, match="duplicate"):
        resolve_parameters([{"name": "a", "expression": 1}, {"name": "a", "expression": 2}])


def test_constraint_types_and_validation() -> None:
    assert {"horizontal", "vertical", "coincident", "distance", "radius", "equal", "parallel", "perpendicular"} <= CONSTRAINT_TYPES
    with pytest.raises(ValidationError, match="Unsupported constraint type"):
        validate_constraints([{"id": "c", "type": "made-up", "a": {"entity": "x"}}], entity_ids={"x"})
    with pytest.raises(ValidationError, match="missing entity"):
        validate_constraints([{"id": "c", "type": "horizontal", "a": {"entity": "nope"}}], entity_ids={"x"})
    with pytest.raises(ValidationError, match="name an entity"):
        validate_constraints([{"id": "c", "type": "coincident", "a": {"entity": "x"}}], entity_ids={"x"})


def rectangle():
    return {
        "id": "s1",
        "entities": [
            {"id": "l1", "type": "LINE", "points": [[0, 1], [10, 1]]},
            {"id": "l2", "type": "LINE", "points": [[10, 1], [10, 11]]},
            {"id": "l3", "type": "LINE", "points": [[10, 11], [0, 11]]},
            {"id": "l4", "type": "LINE", "points": [[0, 11], [0, 1]]},
        ],
    }


def test_solve_makes_horizontal_and_vertical_converge() -> None:
    sketch = rectangle()
    sketch["entities"][0]["points"] = [[0, 1], [10, 1.2]]
    result = solve(sketch, [{"id": "h", "type": "horizontal", "a": {"entity": "l1"}}])
    assert result.converged
    assert result.max_residual <= 1e-8


def test_solve_reports_degrees_of_freedom() -> None:
    result = solve(rectangle(), [], apply=False)
    assert result.converged and result.status == "inactive"
    result = solve(rectangle(), [{"id": "h", "type": "horizontal", "a": {"entity": "l1"}}], apply=False)
    assert result.converged
    assert result.degrees_of_freedom >= 0
    assert result.equations == 1


def test_conflicting_constraints_do_not_partially_apply() -> None:
    sketch = {"id": "s", "entities": [{"id": "l", "type": "LINE", "points": [[0, 0], [10, 0]]}]}
    before = [list(p) for p in sketch["entities"][0]["points"]]
    result = solve(sketch, [
        {"id": "d1", "type": "distance", "a": {"entity": "l", "point": "start"},
         "b": {"entity": "l", "point": "end"}, "value": 10},
        {"id": "d2", "type": "distance", "a": {"entity": "l", "point": "start"},
         "b": {"entity": "l", "point": "end"}, "value": 20},
    ], apply=True)
    assert not result.converged
    # Geometry left untouched on failure.
    assert sketch["entities"][0]["points"] == before
