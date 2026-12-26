"""Sprint 2 (4.4): parameters table editing and dependency invalidation."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.part import PartDocument


def part() -> PartDocument:
    return PartDocument(
        name="P",
        parameters=[{"name": "Width", "expression": 60, "unit": "mm", "comment": ""}],
        features=[{"id": "f1", "type": "extrude",
                   "params": {"sketch": "s1", "distance": "Width/2"}}],
        sketches=[{"id": "s1", "dimensions": [
            {"id": "d1", "type": "distance", "name": "d1", "value": "Width/3", "driving": True}]}],
    )


def test_parameters_view_classifies_user_and_model_rows():
    view = {row["name"]: row for row in part().parameters_view()}
    assert view["Width"]["kind"] == "user"
    assert view["d1"]["kind"] == "model"


def test_edit_parameter_updates_value_and_invalidates_dependents():
    p = part()
    p.edit_parameter("Width", "80")
    assert p.parameters[0]["expression"] == "80"
    assert p.features[0]["status"] == "needs_rebuild"
    assert p.sketches[0]["status"] == "needs_rebuild"


def test_add_parameter_with_unit_and_comment():
    p = part()
    p.edit_parameter("Thickness", "Width/4", unit="mm", comment="plate")
    row = next(row for row in p.parameters if row["name"] == "Thickness")
    assert row["unit"] == "mm" and row["comment"] == "plate"


def test_circular_reference_is_rejected_without_mutating():
    p = part()
    p.edit_parameter("B", 1)
    p.edit_parameter("C", 1)
    p.edit_parameter("B", "C")
    with pytest.raises(ValidationError, match="cycle"):
        p.edit_parameter("C", "B")
    assert next(row for row in p.parameters if row["name"] == "C")["expression"] == 1


def test_rename_updates_all_references():
    p = part()
    p.rename_parameter("Width", "W")
    assert p.features[0]["params"]["distance"] == "W/2"
    assert p.sketches[0]["dimensions"][0]["value"] == "W/3"
    assert p.parameters[0]["name"] == "W"
    assert p.features[0]["status"] == "needs_rebuild"


def test_remove_parameter_validates_remaining_table():
    p = part()
    p.remove_parameter("Width")
    assert p.parameters == []
