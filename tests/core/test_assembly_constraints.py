"""Assembly spatial constraint model and validation."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.assembly import (
    ASSEMBLY_CONSTRAINT_TYPES,
    AssemblyConstraint,
    ConstraintRef,
    DIMENSIONAL_TYPES,
    JOINT_TYPES,
    SpatialConstraints,
)


def test_constraint_types_match_spatial_solver() -> None:
    assert len(ASSEMBLY_CONSTRAINT_TYPES) == 23
    for kind in ("coincident", "distance", "fixed-point", "fixed-entity", "parallel",
                 "same-direction", "opposed", "perpendicular", "angle", "equal-length",
                 "length-ratio", "point-on-line", "point-plane", "plane-mate", "coaxial",
                 "midpoint", "symmetric", "hinge", "slider", "fastened"):
        assert kind in ASSEMBLY_CONSTRAINT_TYPES
    assert {"distance", "angle", "length-ratio"} <= DIMENSIONAL_TYPES
    assert JOINT_TYPES == {"hinge", "slider"}


def test_constraint_ref_entity_or_world() -> None:
    ConstraintRef(entity="part1").validate()
    ConstraintRef(world=[0, 0, 0]).validate()
    with pytest.raises(ValidationError, match="one entity reference or world datum"):
        ConstraintRef().validate()
    with pytest.raises(ValidationError, match="one entity reference or world datum"):
        ConstraintRef(entity="x", world=[0, 0, 0]).validate()


def test_assembly_constraint_round_trip_and_validation() -> None:
    c = AssemblyConstraint(id="mate1", type="coaxial",
                           a=ConstraintRef(entity="p1", local=[0, 0, 0]),
                           b=ConstraintRef(entity="p2", local=[0, 0, 0]))
    c.validate(entity_ids={"p1", "p2"})
    data = c.to_dict()
    assert data["type"] == "coaxial" and data["a"]["entity"] == "p1"
    assert AssemblyConstraint.from_dict(data).to_dict() == data
    with pytest.raises(ValidationError, match="Unsupported assembly constraint type"):
        AssemblyConstraint(id="x", type="nope", a=ConstraintRef(entity="p1"), b=ConstraintRef(entity="p2")).validate()
    with pytest.raises(ValidationError, match="missing entity"):
        AssemblyConstraint(id="x", type="hinge", a=ConstraintRef(entity="p1"), b=ConstraintRef(entity="zzz")).validate(entity_ids={"p1"})
    with pytest.raises(ValidationError, match="identifier"):
        AssemblyConstraint(id="bad id!", type="fastened", a=ConstraintRef(entity="p1"), b=ConstraintRef(entity="p2")).validate()


def test_symmetric_needs_three_refs() -> None:
    c = AssemblyConstraint(id="s", type="symmetric",
                           a=ConstraintRef(entity="p1"), b=ConstraintRef(entity="p2"), c=ConstraintRef(entity="p3"))
    c.validate(entity_ids={"p1", "p2", "p3"})
    with pytest.raises(ValidationError, match="C"):
        AssemblyConstraint(id="s", type="symmetric", a=ConstraintRef(entity="p1"), b=ConstraintRef(entity="p2")).validate()


def test_spatial_constraints_container() -> None:
    settings = SpatialConstraints(enabled=True, constraints=[
        AssemblyConstraint(id="m", type="fastened", a=ConstraintRef(entity="p1"), b=ConstraintRef(entity="p2")),
    ])
    settings.validate(entity_ids={"p1", "p2"})
    assert settings.to_dict()["version"] == 1
    with pytest.raises(ValidationError, match="Duplicate"):
        SpatialConstraints(constraints=[settings.constraints[0], settings.constraints[0]]).validate()
