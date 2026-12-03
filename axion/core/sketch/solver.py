"""Sketch constraint solver interface.

A bounded planar constraint solver already exists in the frontend; porting it
to pure Python is Phase 4. This module defines the stable API and validation,
and currently reports honestly when no solver backend is bound.

Constraint records are `{"id", "type", "a": {...}, "b": {...}, "value": ...}`;
unknown constraint types are rejected. Solving never partially applies
geometry: callers receive a result object.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import ValidationError

CONSTRAINT_TYPES = frozenset({
    "coincident", "horizontal", "vertical", "parallel", "perpendicular",
    "tangent", "equal", "concentric", "midpoint", "symmetric",
    "fixed", "distance", "distance-x", "distance-y", "radius", "diameter", "angle",
})
MAX_CONSTRAINTS = 4096


@dataclass
class SolveResult:
    status: str  # ok | under-constrained | conflicting | unsupported | error
    degrees_of_freedom: int | None = None
    conflicts: list = field(default_factory=list)
    message: str = ""

    def to_dict(self) -> dict:
        return {"status": self.status, "degreesOfFreedom": self.degrees_of_freedom,
                "conflicts": self.conflicts, "message": self.message}


def validate_constraints(constraints: object) -> list:
    if not isinstance(constraints, list):
        raise ValidationError("constraints must be a list.")
    if len(constraints) > MAX_CONSTRAINTS:
        raise ValidationError(f"A sketch accepts at most {MAX_CONSTRAINTS} constraints.")
    for index, constraint in enumerate(constraints):
        if not isinstance(constraint, Mapping):
            raise ValidationError(f"constraints[{index}] must be an object.")
        kind = constraint.get("type")
        if kind not in CONSTRAINT_TYPES:
            raise ValidationError(f"Unsupported constraint type: {kind!r}.")
    return list(constraints)


def solve(sketch: object, constraints: object) -> SolveResult:
    """Validate inputs and report solver availability honestly.

    Constraint validation is pure Python. Geometric solving is not yet bound
    to a backend in the headless core; status `unsupported` signals that the
    caller should use the kernel/frontend solver for now.
    """
    # Local import keeps this module independent of the entity model.
    from axion.core.sketch.entities import Sketch

    if not isinstance(sketch, Sketch):
        sketch = Sketch.from_dict(sketch)
    checked = validate_constraints(constraints)
    sketch.validate()
    return SolveResult(
        status="unsupported",
        message=(
            f"Validated {len(checked)} constraint(s); headless planar solver is not "
            "bound yet. Use the frontend solver or kernel for solved geometry."
        ),
    )
