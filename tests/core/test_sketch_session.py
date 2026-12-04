"""Sketch → Finish Sketch session state machine."""
from __future__ import annotations

import pytest

from axion.core.errors import ValidationError
from axion.core.sketch import MODEL, SKETCH, SketchSession


def test_start_finish_edit_transitions() -> None:
    session = SketchSession()
    assert session.state == MODEL and not session.active
    session.start("s1", {"type": "xy"})
    assert session.state == SKETCH and session.active
    assert session.sketch_id == "s1"
    assert session.plane == {"type": "xy"}
    session.finish()
    assert session.state == MODEL and session.sketch_id is None and session.plane is None
    session.edit("s1", {"type": "face"})
    assert session.active and session.sketch_id == "s1"


def test_start_requires_sketch_id_and_valid_plane() -> None:
    session = SketchSession()
    with pytest.raises(ValidationError):
        session.start("", {"type": "xy"})
    with pytest.raises(ValidationError):
        session.start("s1", {"type": "cylinder"})
    with pytest.raises(ValidationError):
        session.start("s1", "not-a-dict")  # type: ignore[arg-type]
    assert not session.active


def test_finish_is_safe_when_inactive() -> None:
    session = SketchSession()
    session.finish()
    assert session.state == MODEL and session.sketch_id is None


def test_to_dict_shape() -> None:
    session = SketchSession().start("s1", {"type": "xy"})
    data = session.to_dict()
    assert data["active"] is True and data["sketchId"] == "s1" and data["state"] == SKETCH


# ---------------------------------------------------------------- Sprint 1 API
def _session_with_line() -> SketchSession:
    session = SketchSession().start("s1", {"type": "xy"})
    session.add_entity({"id": "l", "type": "line", "points": [[0, 0], [5, 0]]})
    return session


def test_owned_draft_starts_empty() -> None:
    session = SketchSession().start("s1", {"type": "xy"})
    assert session.sketch is not None
    assert session.sketch["entities"] == [] and session.sketch["constraints"] == []
    assert session.sketch["dimensions"] == []


def test_add_entity_validates_and_normalizes() -> None:
    session = _session_with_line()
    assert session.sketch["entities"][0]["type"] == "LINE"   # normalized upper-case
    assert session.sketch["entities"][0]["id"] == "l"
    with pytest.raises(ValidationError):
        session.add_entity({"id": "x", "type": "NOPE", "points": [[0, 0], [1, 1]]})
    with pytest.raises(ValidationError):
        session.add_entity({"id": "x", "type": "LINE", "points": [[0, 0]]})  # too few points


def test_add_entity_requires_active_session() -> None:
    session = SketchSession()
    with pytest.raises(ValidationError):
        session.add_entity({"id": "l", "type": "LINE", "points": [[0, 0], [1, 1]]})


def test_add_constraint_validates_references_and_duplicates() -> None:
    session = _session_with_line()
    session.add_constraint({"id": "h", "type": "horizontal", "a": {"entity": "l"}})
    assert len(session.sketch["constraints"]) == 1
    with pytest.raises(ValidationError):
        session.add_constraint({"id": "x", "type": "horizontal", "a": {"entity": "nope"}})
    with pytest.raises(ValidationError):
        session.add_constraint({"id": "h", "type": "horizontal", "a": {"entity": "l"}})  # dup id
    with pytest.raises(ValidationError):
        session.add_constraint({"id": "x", "type": "made-up", "a": {"entity": "l"}})


def test_add_dimension_assigns_dn_and_validates_refs() -> None:
    session = _session_with_line()
    dim = session.add_dimension({
        "type": "distance",
        "a": {"entity": "l", "point": "start"},
        "b": {"entity": "l", "point": "end"},
        "value": 10,
    })
    assert dim.name == "d1"                      # model parameter dN assigned
    assert len(session.sketch["dimensions"]) == 1
    with pytest.raises(ValidationError):
        session.add_dimension({"type": "distance", "a": {"entity": "nope"}, "b": {"entity": "l"}, "value": 1})
    with pytest.raises(ValidationError):
        session.add_dimension({
            "type": "distance", "name": "d1",
            "a": {"entity": "l", "point": "start"}, "b": {"entity": "l", "point": "end"}, "value": 1,
        })  # duplicate name


def test_solve_applies_driving_dimension() -> None:
    session = _session_with_line()
    session.add_dimension({
        "type": "distance",
        "a": {"entity": "l", "point": "start"},
        "b": {"entity": "l", "point": "end"},
        "value": 10,
    })
    result = session.solve(apply=True)
    assert result.converged
    p0, p1 = session.sketch["entities"][0]["points"][0], session.sketch["entities"][0]["points"][1]
    length = ((p1[0] - p0[0]) ** 2 + (p1[1] - p0[1]) ** 2) ** 0.5
    assert abs(length - 10.0) < 1e-6


def test_solve_requires_active_draft() -> None:
    session = SketchSession()
    with pytest.raises(ValidationError):
        session.solve()


def test_undo_redo_within_sketch_session() -> None:
    session = _session_with_line()
    before = len(session.sketch["entities"])
    session.add_entity({"id": "l2", "type": "LINE", "points": [[1, 1], [2, 2]]})
    assert len(session.sketch["entities"]) == before + 1
    session.undo()
    assert len(session.sketch["entities"]) == before
    session.redo()
    assert len(session.sketch["entities"]) == before + 1


def test_cancel_restores_snapshot_and_discards_edits() -> None:
    original = {"entities": [{"id": "l", "type": "LINE", "points": [[0, 0], [5, 0]]}]}
    snapshot = {"entities": [dict(original["entities"][0])]}
    session = SketchSession().start("s1", {"type": "xy"}, sketch=original)
    session.add_entity({"id": "l2", "type": "LINE", "points": [[1, 1], [2, 2]]})
    session.cancel()
    assert not session.active
    # caller's original mapping untouched; session edits discarded
    assert original == snapshot
    assert session.sketch["entities"] == snapshot["entities"]   # restored pre-start snapshot


def test_set_construction_toggles_and_keeps_out_of_profile() -> None:
    session = _session_with_line()
    session.set_construction("l", True)
    assert session.sketch["entities"][0]["construction"] is True
    session.set_construction("l", False)
    assert session.sketch["entities"][0]["construction"] is False
    with pytest.raises(ValidationError):
        session.set_construction("nope", True)
    with pytest.raises(ValidationError):
        session.set_construction("l", "yes")  # type: ignore[arg-type]


def test_construction_entity_is_not_profile() -> None:
    from axion.core.sketch import validate_profile
    session = _session_with_line()
    session.add_entity({"id": "cl", "type": "LINE", "points": [[0, 0], [3, 3]], "construction": True})
    # construction line does not affect profile validation of the real line
    result = validate_profile(session.sketch["entities"])
    assert not result.ok  # real line alone is open; construction ignored, not counted
    ids = [eid for loop in result.loops for eid in loop.entity_ids]
    assert "cl" not in ids


def test_edit_reenters_existing_sketch_with_draft() -> None:
    session = SketchSession()
    session.edit("s1", {"type": "xy"}, sketch={"entities": [{"id": "l", "type": "LINE", "points": [[0, 0], [1, 1]]}]})
    assert session.active and len(session.sketch["entities"]) == 1

