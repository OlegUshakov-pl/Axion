"""Bill of materials and numbered balloons."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.assembly import AssemblyDocument
from axion.core.drawing import Balloon, BOM, BOMEntry, auto_number, bom_to_balloons, build_bom


def test_bom_entry_and_round_trip() -> None:
    entry = BOMEntry(id="e1", name="Bracket", quantity=2, part="bracket.axprt", material="steel")
    entry.validate(); data = entry.to_dict()
    assert data["quantity"] == 2 and data["material"] == "steel"
    with pytest.raises(ValidationError, match="positive integer"):
        BOMEntry(id="x", name="X", quantity=0).validate()


def test_build_bom_aggregates_components() -> None:
    asm = AssemblyDocument(name="Asm", components=[
        {"id": "c1", "part": "bracket.axprt", "name": "Bracket"},
        {"id": "c2", "part": "bracket.axprt", "name": "Bracket"},
        {"id": "c3", "part": "screw.axprt", "name": "Screw"},
    ])
    bom = build_bom(asm)
    by_name = {e.name if isinstance(e, BOMEntry) else e["name"]: (e.quantity if isinstance(e, BOMEntry) else e["quantity"]) for e in bom.entries}
    assert by_name["Bracket"] == 2 and by_name["Screw"] == 1
    assert bom.total_quantity() == 3
    assert bom.to_dict()["totalQuantity"] == 3


def test_bom_from_dict_validation() -> None:
    bom = BOM(entries=[BOMEntry(id="e1", name="X", quantity=1)])
    assert BOM.from_dict(bom.to_dict()).total_quantity() == 1
    with pytest.raises(ValidationError, match="Duplicate BOM entry id"):
        BOM(entries=[BOMEntry(id="e", name="A", quantity=1), BOMEntry(id="e", name="B", quantity=1)]).validate()


def test_balloons_auto_number_from_one() -> None:
    balloons = auto_number(["e1", {"entity": "e2", "label": "Part B"}, {"entity": "e3", "position": [5, 5]}])
    assert [b.number for b in balloons] == [1, 2, 3]
    assert balloons[0].id == "balloon-1"
    assert balloons[1].label == "Part B"
    assert balloons[2].position == [5, 5]
    assert balloons[0].to_dict()["number"] == 1
    with pytest.raises(ValidationError, match="non-empty string"):
        auto_number([""])


def test_bom_to_balloons() -> None:
    bom = BOM(entries=[BOMEntry(id="e1", name="A", quantity=1), BOMEntry(id="e2", name="B", quantity=1)])
    balloons = bom_to_balloons(bom)
    assert [b.number for b in balloons] == [1, 2]
    assert balloons[0].bom_entry == "e1"
    assert balloons[1].label == "B"
