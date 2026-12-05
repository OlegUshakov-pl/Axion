"""BUG-1 (AXION-FUSION-WORKFLOW.md): dimension type follows placement +
live re-solve + driving/reference + DOF status."""
from __future__ import annotations

from axion.core.sketch import (
    SketchDimension,
    SketchSession,
    diagnostics,
    dimension_type_for_placement,
)


def test_distance_placed_mostly_horizontal_becomes_horizontal() -> None:
    assert dimension_type_for_placement((0, 0), (10, 0), (5, 8)) == "vertical"
    assert dimension_type_for_placement((0, 0), (10, 0), (18, 5)) == "horizontal"
    assert dimension_type_for_placement((0, 0), (0, 10), (8, 5)) == "horizontal"
    assert dimension_type_for_placement((0, 0), (10, 0), (5, -8)) == "vertical"


def test_placement_rule_only_rewrites_plain_distance() -> None:
    assert dimension_type_for_placement((0, 0), (10, 0), (99, 99), base="radius") == "radius"
    assert dimension_type_for_placement((0, 0), (10, 0), None) == "distance"
    # (5,5) sits above the midpoint -> offset dy=5, dx=0 -> vertical
    assert dimension_type_for_placement((0, 0), (10, 0), (5, 5)) == "vertical"


def _rectangle(origin_pinned: bool) -> SketchSession:
    s = SketchSession().start("s1", {"type": "xy"})
    pts = [(0, 0), (10, 0), (10, 10), (0, 10)]
    for i in range(4):
        a, b = pts[i], pts[(i + 1) % 4]
        s.add_entity({"id": f"l{i}", "type": "LINE", "points": [list(a), list(b)]})
    for i in range(4):
        s.add_constraint({"id": f"c{i}", "type": "coincident",
                          "a": {"entity": f"l{i}", "point": "end"},
                          "b": {"entity": f"l{(i + 1) % 4}", "point": "start"}})
    for cid, kind, ent in (("h0", "horizontal", "l0"), ("h2", "horizontal", "l2"),
                           ("v1", "vertical", "l1"), ("v3", "vertical", "l3")):
        s.add_constraint({"id": cid, "type": kind, "a": {"entity": ent}})
    if origin_pinned:
        s.add_constraint({"id": "fix", "type": "fixed", "a": {"entity": "l0", "point": "start"}, "target": [0, 0]})
    return s


def test_t4_fully_constrained_rectangle_dof_zero() -> None:
    s = _rectangle(origin_pinned=True)
    s.add_dimension(SketchDimension(type="horizontal", a={"entity": "l0", "point": "start"},
                                    b={"entity": "l0", "point": "end"}, value=10))
    s.add_dimension(SketchDimension(type="vertical", a={"entity": "l1", "point": "start"},
                                    b={"entity": "l1", "point": "end"}, value=10))
    d = diagnostics(s.solve())
    assert d.status == "fully_constrained" and d.dof == 0


def test_t4_third_driving_dimension_on_same_size_over_constrained() -> None:
    s = _rectangle(origin_pinned=True)
    s.add_dimension(SketchDimension(type="horizontal", a={"entity": "l0", "point": "start"},
                                    b={"entity": "l0", "point": "end"}, value=10))
    s.add_dimension(SketchDimension(type="vertical", a={"entity": "l1", "point": "start"},
                                    b={"entity": "l1", "point": "end"}, value=10))
    s.add_dimension(SketchDimension(type="horizontal", a={"entity": "l0", "point": "start"},
                                    b={"entity": "l0", "point": "end"}, value=10))
    d = diagnostics(s.solve())
    assert d.status == "over_constrained"
    assert d.redundant_constraints  # conflicting/redundant reported, document still usable


def test_driving_dimension_resolves_live_reference_only_measures() -> None:
    s = _rectangle(origin_pinned=True)
    dim = s.add_dimension(SketchDimension(type="horizontal", a={"entity": "l0", "point": "start"},
                                          b={"entity": "l0", "point": "end"}, value=10))
    # live re-solve inside sketch, no Finish
    s.solve()
    line = next(e for e in s.sketch["entities"] if e["id"] == "l0")
    assert abs((line["points"][1][0] - line["points"][0][0]) - 10) < 1e-6
    # edit value -> re-solve -> geometry moves immediately
    dim.value = 25
    s.solve()
    line = next(e for e in s.sketch["entities"] if e["id"] == "l0")
    assert abs((line["points"][1][0] - line["points"][0][0]) - 25) < 1e-6
