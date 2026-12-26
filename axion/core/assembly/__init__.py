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
from axion.core.assembly.operations import (
    broken_links, find_file, insert_component, move_component,
    replace_component, rotate_component, set_ground, solve_assembly, subassemblies,
)
from axion.core.assembly.checks import clearance, component_bounds, interference, mesh_interference
