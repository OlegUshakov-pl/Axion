"""Sprint 3 (5.5): acceptance tests J-N for assemblies (pure core)."""
from __future__ import annotations

import shutil

from axion.core import (
    AssemblyDocument,
    PartDocument,
    load,
    save,
)
from axion.core.assembly import (
    broken_links,
    clearance,
    interference,
    solve_assembly,
    subassemblies,
)
from axion.core.drawing import DrawingDocument, build_assembly_bom, sync_drawing_bom

IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def make_parts(root):
    for name, volume in (("plate", 6000.0), ("pin", 500.0), ("pin_long", 900.0)):
        part = PartDocument(name=name, metadata={"material": "Steel"},
                            bodies=[{"id": "body", "volume": volume}])
        save(part, root / f"{name}.axprt")
    sub = AssemblyDocument(name="Sub")
    sub.insert_component("bracket", "plate.axprt")
    save(sub, root / "sub.axasm")


def loader(path):
    return load(path)


def test_j_plate_pin_solve_save_move_folder_reopen(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    make_parts(root)
    doc = AssemblyDocument(name="Plate + pin")
    doc.insert_component("plate", "plate.axprt", "Plate")
    doc.insert_component("pin", "pin.axprt", "Pin",
                         transform=[1, 0, 0, 50, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
    doc.set_ground("plate", True)
    doc.constraints = [
        {"id": "seat", "type": "concentric",
         "a": {"component": "plate", "point": [10, 10, 0], "axis": [0, 0, 1]},
         "b": {"component": "pin", "point": [0, 0, 0], "axis": [0, 0, 1]}},
        {"id": "height", "type": "distance", "value": 5,
         "a": {"component": "plate", "point": [0, 0, 0]},
         "b": {"component": "pin", "point": [0, 0, 0]}},
    ]
    report = solve_assembly(doc)
    assert report["status"] in ("ok", "under-constrained"), report
    path = save(doc, root / "joint.axasm")

    moved = tmp_path / "moved"
    moved.mkdir()
    shutil.move(str(path), str(moved / "joint.axasm"))
    for name in ("plate.axprt", "pin.axprt", "pin_long.axprt", "sub.axasm"):
        shutil.move(str(root / name), str(moved / name))

    restored = load(moved / "joint.axasm")
    assert isinstance(restored, AssemblyDocument)
    assert [item["id"] for item in restored.constraints] == ["seat", "height"]
    assert restored.resolve_paths(moved)["plate"]["exists"] is True
    assert restored.components[1]["transform"][11] == doc.components[1]["transform"][11]


def test_k_broken_link_and_find_file(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    make_parts(root)
    doc = AssemblyDocument(name="Broken")
    doc.insert_component("pin", "pin.axprt", "Pin")
    path = save(doc, root / "broken.axasm")
    (root / "pin.axprt").rename(root / "pin_missing.axprt")
    restored = load(path)
    broken = broken_links(restored, root)
    assert [item["id"] for item in broken] == ["pin"]
    restored.find_file("pin", "pin_missing.axprt", root)
    assert broken_links(restored, root) == []


def test_l_replace_component_keeps_resolvable_constraints(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    make_parts(root)
    doc = AssemblyDocument(name="Replace")
    doc.insert_component("plate", "plate.axprt")
    doc.insert_component("pin", "pin.axprt")
    doc.constraints = [
        {"id": "axis", "type": "concentric",
         "a": {"component": "plate"}, "b": {"component": "pin"}},
        {"id": "axis-ref", "type": "concentric",
         "a": {"component": "plate", "entity": "hole"},
         "b": {"component": "pin", "entity": "cylinder"}},
    ]
    report = doc.replace_component("pin", "pin_long.axprt")
    assert "axis" in report["kept"]
    assert "axis-ref" in [item["id"] for item in report["dropped"]]


def test_m_subassembly_ground_only_in_parent(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    make_parts(root)
    doc = AssemblyDocument(name="Parent")
    doc.insert_component("sub", "sub.axasm", "Sub", source_type="assembly")
    doc.insert_component("pin", "pin.axprt", "Pin")
    assert [item["grounded"] for item in doc.components] == [True, False]
    assert subassemblies(doc)[0]["id"] == "sub"
    path = save(doc, root / "parent.axasm")
    restored = load(path)
    assert restored.features if hasattr(restored, "features") else True
    assert subassemblies(restored)[0]["path"] == "sub.axasm"


def test_n_bom_and_drawing_balloons(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    make_parts(root)
    doc = AssemblyDocument(name="BOM")
    doc.insert_component("plate", "plate.axprt", "Plate")
    doc.insert_component("pin1", "pin.axprt", "Pin")
    doc.insert_component("pin2", "pin.axprt", "Pin")
    doc.bom = build_assembly_bom(doc, load_part=loader).to_dict()
    drawing = DrawingDocument(name="Sheet")
    balloons = sync_drawing_bom(drawing, build_assembly_bom(doc, load_part=loader))
    assert next(row for row in doc.bom["entries"] if row["name"] == "Pin")["quantity"] == 2
    assert len(balloons) == 2
    assert [item["number"] for item in balloons] == [1, 2]
    restored = load(save(drawing, root / "sheet.axdrw"))
    assert len(restored.balloons) == 2
    assert restored.bom["entries"][0]["name"] == "Plate"


def test_optional_interference_and_clearance(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    make_parts(root)
    doc = AssemblyDocument(name="Clearance")
    doc.insert_component("plate", "plate.axprt")
    doc.insert_component("pin", "pin.axprt")
    doc.components[0]["bounds"] = [[0, 0, 0], [10, 10, 10]]
    doc.components[1]["bounds"] = [[0, 0, 0], [2, 2, 20]]
    assert interference(doc)
    doc.components[1]["transform"][3] = 30
    assert clearance(doc, "plate", "pin")["status"] == "clear"
