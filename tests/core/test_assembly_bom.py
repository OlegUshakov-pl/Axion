"""Sprint 3 (5.3): assembly BOM with quantity, material, mass and CSV export."""
from __future__ import annotations

import csv
import io

from axion.core.assembly import AssemblyDocument
from axion.core.drawing import DrawingDocument, bom_csv, build_assembly_bom, sync_drawing_bom


def assembly():
    doc = AssemblyDocument(name="Plate + pins")
    doc.insert_component("plate", "plate.axprt", "Plate")
    doc.insert_component("pin1", "pin.axprt", "Pin")
    doc.insert_component("pin2", "pin.axprt", "Pin")
    return doc


def load_part(path):
    return {
        "metadata": {"material": "Steel", "description": "Precision pin"},
        "bodies": [{"volume": 1000.0}],
    }


def test_bom_quantities_and_metadata():
    bom = build_assembly_bom(assembly(), load_part=load_part)
    assert bom.total_quantity() == 3
    rows = {row["part"]: row for row in bom.to_dict()["entries"]}
    assert rows["plate.axprt"]["quantity"] == 1
    assert rows["pin.axprt"]["quantity"] == 2
    assert rows["pin.axprt"]["material"] == "Steel"
    assert rows["pin.axprt"]["mass"] == 1000.0


def test_bom_without_loader_reports_mass_as_dash():
    bom = build_assembly_bom(assembly())
    assert all(row["mass"] == "-" for row in bom.to_dict()["entries"])


def test_csv_export_round_trip():
    bom = build_assembly_bom(assembly(), load_part=load_part)
    rows = list(csv.DictReader(io.StringIO(bom_csv(bom))))
    assert len(rows) == 2
    assert next(row for row in rows if row["name"] == "Pin")["quantity"] == "2"


def test_drawing_balloons_follow_bom_after_quantity_change():
    doc = assembly()
    drawing = DrawingDocument(name="Assembly sheet")
    bom = build_assembly_bom(doc, load_part=load_part)
    balloons = sync_drawing_bom(drawing, bom)
    assert len(balloons) == len(bom.entries)
    doc.insert_component("pin3", "pin.axprt", "Pin")
    bom = build_assembly_bom(doc, load_part=load_part)
    balloons = sync_drawing_bom(drawing, bom)
    assert next(row for row in drawing.bom["entries"] if row["name"] == "Pin")["quantity"] == 3
    assert [item["number"] for item in balloons] == [1, 2]
