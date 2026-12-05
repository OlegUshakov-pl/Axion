"""Assembly documents: component instances and assembly constraints."""
from __future__ import annotations

from axion.core.assembly.constraints import (
    ASSEMBLY_CONSTRAINT_TYPES,
    AssemblyConstraint,
    ConstraintRef,
    DIMENSIONAL_TYPES,
    JOINT_TYPES,
    SpatialConstraints,
)
from axion.core.assembly.document import AssemblyDocument

__all__ = [
    "ASSEMBLY_CONSTRAINT_TYPES", "AssemblyConstraint", "AssemblyDocument",
    "ConstraintRef", "DIMENSIONAL_TYPES", "JOINT_TYPES", "SpatialConstraints",
]
from axion.core.assembly.solver import SolveResult, solve
