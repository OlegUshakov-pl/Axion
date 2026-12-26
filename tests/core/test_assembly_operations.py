"""Sprint 3 (5.2): insert, ground, solve, move, replace and broken links."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.assembly import AssemblyDocument

IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def document(tmp_path):
    root = tmp_path / "assembly"
    root.mkdir(exist_ok=True)
    (root / "plate.axprt").write_bytes(b"part")
    (root / "pin.axprt").write_bytes(b"part")
    (root / "sub.axasm").write_bytes(b"assembly")
    return AssemblyDocument(name="Asm"), root


def test_insert_grounds_first_component_and_rejects_absolute_paths(tmp_path):
    doc, _ = document(tmp_path)
    plate = doc.insert_component("plate", "plate.axprt", "Plate")
    assert plate["grounded"] is True
    pin = doc.insert_component("pin", "pin.axprt", "Pin")
    assert pin["grounded"] is False
    with pytest.raises(ValidationError, match="inside"):
        doc.insert_component("bad", str(tmp_path / "plate.axprt"))
    with pytest.raises(ValidationError, match="Duplicate"):
        doc.insert_component("plate", "plate.axprt")


def test_solve_caches_transforms_and_respects_ground(tmp_path):
    doc, _ = document(tmp_path)
    doc.insert_component("plate", "plate.axprt")
    doc.insert_component("pin", "pin.axprt", transform=[1, 0, 0, 50, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
    doc.constraints.append({
        "id": "seat", "type": "coincident",
        "a": {"component": "plate", "point": [10, 10, 0]},
        "b": {"component": "pin", "point": [0, 0, 0]},
    })
    report = doc.solve()
    assert report["status"] in ("ok", "under-constrained")
    plate = next(c for c in doc.components if c["id"] == "plate")
    pin = next(c for c in doc.components if c["id"] == "pin")
    assert plate["transform"] == IDENTITY
    assert pin["transform"][3:11:4] == pytest.approx([10, 10], abs=1e-3)


def test_move_and_rotate_are_rejected_for_grounded_component(tmp_path):
    doc, _ = document(tmp_path)
    doc.insert_component("plate", "plate.axprt")
    doc.insert_component("pin", "pin.axprt")
    with pytest.raises(ValidationError, match="grounded"):
        doc.move_component("plate", IDENTITY)
    with pytest.raises(ValidationError, match="grounded"):
        doc.rotate_component("plate", [0, 0, 1], 90)
    doc.move_component("pin", [1, 0, 0, 5, 0, 1, 0, 6, 0, 0, 1, 0, 0, 0, 0, 1])
    doc.rotate_component("pin", [0, 0, 1], 90)
    pin = next(c for c in doc.components if c["id"] == "pin")
    assert pin["transform"][7] == pytest.approx(6.0)


def test_replace_keeps_simple_constraints_and_reports_broken_refs(tmp_path):
    doc, _ = document(tmp_path)
    doc.insert_component("plate", "plate.axprt")
    doc.insert_component("pin", "pin.axprt")
    doc.constraints = [
        {"id": "simple", "type": "coincident",
         "a": {"component": "plate"}, "b": {"component": "pin"}},
        {"id": "geometry", "type": "concentric",
         "a": {"component": "plate", "entity": "hole-face"},
         "b": {"component": "pin", "entity": "axis"}},
    ]
    report = doc.replace_component("pin", "pin_long.axprt")
    assert "simple" in report["kept"]
    assert [item["id"] for item in report["dropped"]] == ["geometry"]
    geometry = next(c for c in doc.constraints if c["id"] == "geometry")
    assert geometry["status"] == "broken_ref"


def test_broken_link_find_file_and_subassemblies(tmp_path):
    doc, root = document(tmp_path)
    doc.insert_component("plate", "plate.axprt")
    doc.insert_component("missing", "gone.axprt")
    doc.insert_component("sub", "sub.axasm", source_type="assembly")
    broken = doc.broken_links(root)
    assert [item["id"] for item in broken] == ["missing"]
    missing = next(c for c in doc.components if c["id"] == "missing")
    assert missing["status"] == "broken_link"
    doc.find_file("missing", "pin.axprt", root)
    assert missing["status"] == "ok"
    assert [item["id"] for item in doc.subassemblies()] == ["sub"]


def test_round_trip_preserves_transforms_and_ground(tmp_path):
    doc, _ = document(tmp_path)
    doc.insert_component("plate", "plate.axprt")
    doc.insert_component("pin", "pin.axprt")
    saved = doc.to_dict()
    restored = AssemblyDocument.from_dict(saved)
    assert [c["grounded"] for c in restored.components] == [True, False]
    assert restored.components[1]["transform"] == doc.components[1]["transform"]
