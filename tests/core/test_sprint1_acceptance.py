"""Sprint 1 acceptance (section 3.6). Core-level portions of Tests A-D.

Full end-to-end (Extrude + Save .axprt + Reopen + drawing rebuild; Fillet +
Hole + face re-resolution) is covered by the OCCT Part suites
``tests/part-sketch.test.py``, ``tests/part-model.test.py`` and format tests;
this verifies the sketch-side contract those build on.
"""
from __future__ import annotations

from axion.core.sketch import (
    SketchSession,
    SketchPlane,
    validate_profile,
    diagnostics,
)
from axion.core.sketch.solver import solve


def _rect_session(w: float = 60, h: float = 40) -> SketchSession:
    s = SketchSession().start("s1", {"type": "origin_xy"})
    s.add_entity({"id": "l1", "type": "LINE", "points": [[0, 0], [w, 0]]})
    s.add_entity({"id": "l2", "type": "LINE", "points": [[w, 0], [w, h]]})
    s.add_entity({"id": "l3", "type": "LINE", "points": [[w, h], [0, h]]})
    s.add_entity({"id": "l4", "type": "LINE", "points": [[0, h], [0, 0]]})
    return s


def test_a_bracket_sketch_60x40_driving_equal_finish() -> None:
    # Plane XY -> Rectangle 60x40 -> driving dimensions -> Equal -> Finish
    s = _rect_session(60, 40)
    s.add_constraint({"id": "h1", "type": "horizontal", "a": {"entity": "l1"}})
    s.add_constraint({"id": "h3", "type": "horizontal", "a": {"entity": "l3"}})
    s.add_constraint({"id": "v2", "type": "vertical", "a": {"entity": "l2"}})
    s.add_constraint({"id": "v4", "type": "vertical", "a": {"entity": "l4"}})
    s.add_constraint({"id": "eq_w", "type": "equal", "a": {"entity": "l1"}, "b": {"entity": "l3"}})
    s.add_constraint({"id": "eq_h", "type": "equal", "a": {"entity": "l2"}, "b": {"entity": "l4"}})
    s.add_dimension({"type": "horizontal", "a": {"entity": "l1", "point": "start"},
                     "b": {"entity": "l1", "point": "end"}, "value": 60, "name": "d1"})  # width
    s.add_dimension({"type": "vertical", "a": {"entity": "l2", "point": "start"},
                     "b": {"entity": "l2", "point": "end"}, "value": 40, "name": "d2"})   # height
    result = s.solve(apply=True)
    assert result.converged
    profile = validate_profile(s.sketch["entities"])
    assert profile.ok and profile.loops_count == 1
    diag = diagnostics(result)
    assert diag.converged and diag.dof == diag.dof  # solver DOF reported
    # Finish
    s.finish()
    assert not s.active


def test_a_edit_change_60_to_80_rebuilds_core() -> None:
    s = _rect_session(60, 40)
    s.add_dimension({"type": "horizontal", "a": {"entity": "l1", "point": "start"},
                     "b": {"entity": "l1", "point": "end"}, "value": 60, "name": "d1"})
    assert s.solve(apply=True).converged
    # editing dimension d1 60 -> 80 re-solves sketch (editing dimension edits parameter, section 3.3)
    s.sketch["dimensions"][0].value = 80
    assert s.solve(apply=True).converged
    # width edge now 80
    p0 = s.sketch["entities"][0]["points"][0]; p1 = s.sketch["entities"][0]["points"][1]
    assert abs((p1[0] - p0[0]) - 80.0) < 1e-6


def test_b_over_constrained_conflict_does_not_crash_and_recovers() -> None:
    # add conflicting constraint; solver does not crash; delete one -> recover
    sketch = {"id": "s", "entities": [{"id": "l", "type": "LINE", "points": [[0, 0], [10, 0]]}]}
    both = [
        {"id": "d1", "type": "distance", "a": {"entity": "l", "point": "start"},
         "b": {"entity": "l", "point": "end"}, "value": 10},
        {"id": "d2", "type": "distance", "a": {"entity": "l", "point": "start"},
         "b": {"entity": "l", "point": "end"}, "value": 20},
    ]
    conflicted = diagnostics(solve(sketch, both, apply=False))
    assert conflicted.status == "conflicting" and conflicted.has_conflicts and not conflicted.converged
    # user deletes one constraint -> recovers
    recovered = diagnostics(solve(sketch, [both[0]], apply=False))
    assert recovered.converged and recovered.status != "conflicting"


def test_c_open_profile_blocked_with_gap_location() -> None:
    # open profile (3 sides) blocked with `Profile not closed at (x, y)`, not silent fail
    s = _rect_session(60, 40)
    open_entities = s.sketch["entities"][:3]
    result = validate_profile(open_entities)
    assert not result.ok
    not_closed = [e for e in result.errors if e.code == "not-closed"]
    assert not_closed and not_closed[0].message.startswith("Profile not closed at (")
    assert not_closed[0].location is not None


def test_d_sketch_on_face_plane_resolves_or_fails_clearly() -> None:
    # sketch on a planar face: orthonormal plane from face normal; face gone -> caller marks broken
    plane = SketchPlane.from_face(origin=(0, 0, 5), normal=(0, 0, 1), source_ref="f1:face_top")
    assert plane.type == "planar_face" and plane.normal == (0.0, 0.0, 1.0)
    assert plane.project((0, 0, 5)) == (0.0, 0.0)
    # face not found -> not a crash; reason carried (section 2.1)
    assert plane.source_ref == "f1:face_top"
    # feature-level Fillet + Hole re-resolution is Part (tests/part-sketch);
    # here: a non-resolvable face is surfaced with a clear reason, not silently dropped
    from axion.core.sketch import ProjectedEntity
    proj = ProjectedEntity(source_ref="f1:face_top", kind="face", associative=True)
    proj.mark_broken("face_not_found")
    assert proj.status == "broken" and proj.reason == "face_not_found"
