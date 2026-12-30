"""Assembly documents: component instances and assembly constraints."""
from __future__ import annotations

from axion.core.assembly.checks import clearance, component_bounds, interference, mesh_interference
from axion.core.assembly.constraints import (
    ASSEMBLY_CONSTRAINT_TYPES,
    DIMENSIONAL_TYPES,
    JOINT_TYPES,
    AssemblyConstraint,
    ConstraintRef,
    SpatialConstraints,
)
from axion.core.assembly.document import AssemblyDocument
from axion.core.assembly.operations import (
    broken_links,
    find_file,
    insert_component,
    move_component,
    replace_component,
    rotate_component,
    set_ground,
    solve_assembly,
    subassemblies,
)
from axion.core.assembly.solver import SolveResult, solve

__all__ = [
    "ASSEMBLY_CONSTRAINT_TYPES", "AssemblyConstraint", "AssemblyDocument",
    "ConstraintRef", "DIMENSIONAL_TYPES", "JOINT_TYPES", "SpatialConstraints",
    "clearance", "component_bounds", "interference", "mesh_interference",
    "broken_links", "find_file", "insert_component", "move_component",
    "replace_component", "rotate_component", "set_ground", "solve_assembly",
    "subassemblies", "SolveResult", "solve",
]
