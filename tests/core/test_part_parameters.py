"""Sprint 2 (4.4) + 2.6: named Parameters table, formulas, rename propagation."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.part import add_parameter, rename_parameter, resolve_part_parameters, set_parameter


def test_resolve_formula_order_and_values() -> None:
    rows = [
        {"name": "Width", "expression": 60, "unit": "mm", "comment": ""},
        {"name": "Height", "expression": "Width * 0.5", "unit": "mm", "comment": ""},
        {"name": "Depth", "expression": "Height + 5", "unit": "mm", "comment": ""},
    ]
    assert resolve_part_parameters(rows) == {"Width": 60.0, "Height": 30.0, "Depth": 35.0}


def test_circular_reference_rejected() -> None:
    with pytest.raises(ValidationError):
        resolve_part_parameters([{"name": "a", "expression": "b"}, {"name": "b", "expression": "a"}])


def test_add_parameter_validates_and_dedupes() -> None:
    rows = add_parameter([], "Width", 60)
    assert rows[0]["name"] == "Width" and resolve_part_parameters(rows)["Width"] == 60.0
    with pytest.raises(ValidationError):
        add_parameter(rows, "Width", 1)
    with pytest.raises(ValidationError):
        add_parameter(rows, "1x", 1)
    with pytest.raises(ValidationError):
        add_parameter([{"name": "a", "expression": 1}], "b", "a + c")  # unknown ref c


def test_set_parameter_revalidates() -> None:
    rows = [{"name": "Width", "expression": 60}, {"name": "Height", "expression": "Width*0.5"}]
    out = set_parameter(rows, "Width", 80)
    assert resolve_part_parameters(out)["Height"] == 40.0
    with pytest.raises(ValidationError):
        set_parameter(rows, "nope", 1)
    with pytest.raises(ValidationError):
        set_parameter(rows, "Height", "Height + 1")   # self-cycle


def test_rename_updates_all_references() -> None:
    rows = [
        {"name": "Width", "expression": 60},
        {"name": "Height", "expression": "Width * 0.5"},
        {"name": "Depth", "expression": "Width + Width_pad + 2 * Width"},
        {"name": "Width_pad", "expression": 3},
    ]
    out = rename_parameter(rows, "Width", "Breadth")
    names = {r["name"] for r in out}
    assert "Width" not in names and "Breadth" in names and "Width_pad" in names  # whole-word only
    by_name = {r["name"]: r["expression"] for r in out}
    assert by_name["Height"] == "Breadth * 0.5"
    assert by_name["Depth"] == "Breadth + Width_pad + 2 * Breadth"
    assert resolve_part_parameters(out)["Depth"] == 60 + 3 + 120


def test_rename_rejects_invalid_duplicate_unknown() -> None:
    rows = [{"name": "a", "expression": 1}, {"name": "b", "expression": "a"}]
    with pytest.raises(ValidationError):
        rename_parameter(rows, "a", "1x")
    with pytest.raises(ValidationError):
        rename_parameter(rows, "a", "b")     # duplicate
    with pytest.raises(ValidationError):
        rename_parameter(rows, "nope", "x")  # unknown


def test_rename_preserves_non_string_expressions() -> None:
    rows = [{"name": "a", "expression": 5}, {"name": "b", "expression": 3}]
    out = rename_parameter(rows, "a", "z")
    assert {r["name"] for r in out} == {"z", "b"} and resolve_part_parameters(out)["z"] == 5.0
