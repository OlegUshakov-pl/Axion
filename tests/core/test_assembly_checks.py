"""Sprint 3 (5.4): interference and clearance checks."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.assembly import AssemblyDocument
from axion.core.assembly.checks import clearance, interference, mesh_interference


def part(bounds=None):
    data = {"metadata": {}, "bodies": [{
        "mesh": {"vertices": [[0, 0, 0], [1, 0, 0], [0, 1, 0]],
                 "faces": [[0, 1, 2]]}}]}
    if bounds is not None:
        data["bodies"][0]["bounds"] = bounds
    return data


def assembly():
    doc = AssemblyDocument(name="Checks")
    doc.insert_component("a", "a.axprt")
    doc.insert_component("b", "b.axprt", transform=[1, 0, 0, 2, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
    doc.components[0]["bounds"] = [[0, 0, 0], [1, 1, 1]]
    doc.components[1]["bounds"] = [[0, 0, 0], [1, 1, 1]]
    return doc


def test_interference_lists_overlapping_pairs():
    doc = assembly()
    doc.components[1]['transform'][3] = 0.5
    result = interference(doc)
    assert len(result) == 1
    assert {result[0]["a"], result[0]["b"]} == {"a", "b"}
    assert result[0]["level"] == "bounding-box"


def test_clearance_reports_separation():
    doc = assembly()
    doc.components[1]["transform"][3] = 5
    result = clearance(doc, "a", "b")
    assert result["clearance"] == pytest.approx(4.0)
    assert result["status"] == "clear"
    with pytest.raises(ValidationError):
        clearance(doc, "a", "missing")


def test_mesh_interference_refines_candidates():
    doc = assembly()
    doc.components[1]["transform"][3] = 5
    result = interference(doc)
    assert result == []
    doc.components[1]["transform"][3] = 0.5
    refined = mesh_interference(doc, load_part=lambda path: part())
    assert refined and refined[0]["level"] == "mesh"


def test_suppressed_components_are_ignored():
    doc = assembly()
    doc.components[1]["suppressed"] = True
    assert interference(doc) == []
