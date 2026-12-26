"""Sprint 3 (5.1): rigid-body assembly solver."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.assembly import SolveResult, solve

IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def translation(x: float, y: float, z: float) -> list:
    return [1, 0, 0, x, 0, 1, 0, y, 0, 0, 1, z, 0, 0, 0, 1]


def point(matrix: list) -> list:
    return [matrix[3], matrix[7], matrix[11]]


def assembly(transform=None):
    return {
        "components": [
            {"id": "plate", "grounded": True, "transform": IDENTITY},
            {"id": "pin", "transform": transform or translation(50, 50, 50)},
        ],
        "constraints": [{
            "id": "seat", "type": "coincident",
            "a": {"component": "plate", "point": [10, 10, 0]},
            "b": {"component": "pin", "point": [0, 0, 0]},
        }],
    }


def test_coincident_moves_pin_and_keeps_ground_still():
    result = solve(assembly())
    assert isinstance(result, SolveResult)
    assert result.status in ("ok", "under-constrained")
    assert result.transforms["plate"] == IDENTITY
    assert point(result.transforms["pin"]) == pytest.approx([10, 10, 0], abs=1e-3)


def test_grounded_component_never_moves():
    source = assembly()
    source["components"][1]["grounded"] = True
    result = solve(source)
    assert result.transforms["pin"] == translation(50, 50, 50)
    assert "seat" in [item["id"] for item in result.conflicting_constraints]


def test_solver_is_deterministic():
    first = solve(assembly())
    second = solve(assembly())
    assert first.to_dict() == second.to_dict()


def test_small_input_change_moves_component_small_distance():
    first = solve(assembly())
    changed = assembly()
    changed["constraints"][0]["a"]["point"] = [10.1, 10, 0]
    second = solve(changed)
    assert 0.0 < abs(point(second.transforms["pin"])[0] - point(first.transforms["pin"])[0]) < 0.2


def test_failed_solve_keeps_previous_transform_and_reports_conflict():
    source = assembly()
    source["components"][0]["transform"] = IDENTITY
    source["components"].append({"id": "other", "grounded": True, "transform": translation(100, 0, 0)})
    source["constraints"][0]["b"] = {"component": "other", "point": [0, 0, 0]}
    # A second coincident constraint forces 'pin' to two far apart points.
    source["constraints"].append({
        "id": "impossible", "type": "coincident",
        "a": {"component": "plate", "point": [10, 10, 0]},
        "b": {"component": "pin", "point": [0, 0, 0]},
    })
    initial = translation(50, 50, 50)
    result = solve(source, initial={"pin": initial})
    assert result.status == "failed"
    assert result.transforms["pin"] == initial
    assert result.error and result.conflicting_constraints


def test_no_constraints_reports_all_dof():
    source = assembly()
    source["constraints"] = []
    result = solve(source)
    assert result.status == "inactive"
    assert result.dof_per_component["pin"] == 6
    assert result.dof_per_component["plate"] == 0


def test_invalid_tolerance_rejected():
    with pytest.raises(ValidationError):
        solve(assembly(), tolerance=0)
