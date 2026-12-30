"""SketchDimension model + driving-dimension linkage (Sprint 1, sections 2.3 / 3.3).

A :class:`SketchDimension` is a measurable (and optionally driving) dimension
on a sketch. This module is intentionally *additive*: it converts a dimension
into the constraint records the existing bounded solver already consumes, and
into a named model parameter row for :func:`resolve_parameters`. It does not
rebuild parts; full Parameters-table wiring and rename propagation across a
document live in Sprint 2 (section 4.4).

Spec section 2.3:
- ``type``: ``distance | horizontal | vertical | angle | radius | diameter``
- ``value``: float, or an expression string referencing parameters
  (e.g. ``"Width * 2 + 5"``); evaluated by ``solver.evaluate``.
- ``driving``: default True. A driving dimension changes geometry via the
  solver; a reference dimension only measures.
- ``name``: e.g. ``d1``. Every driving dimension creates/links a model
  parameter named ``dN`` (section 3.3).

Linkage (section 3.3):
- :meth:`SketchDimension.to_parameter_row` -> ``{"name", "expression"}`` for
  ``solver.resolve_parameters``; only driving dimensions emit a row.
- :meth:`SketchDimension.to_constraint` -> a solver constraint whose ``value``
  references the dimension's own parameter name (driving) or keeps it
  non-driving (reference), so editing the parameter re-solves geometry.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from axion.core.errors import ValidationError
from axion.core.sketch.solver import evaluate, identifier

DIMENSION_TYPES = frozenset({
    "distance", "horizontal", "vertical", "angle", "radius", "diameter",
})

# SketchDimension type -> solver constraint type.
DIMENSION_TO_CONSTRAINT = {
    "distance": "distance",
    "horizontal": "distance-x",
    "vertical": "distance-y",
    "angle": "angle",
    "radius": "radius",
    "diameter": "diameter",
}

# Which reference slots each dimension type needs.
_NEEDS_B = frozenset({"distance", "horizontal", "vertical", "angle"})
_MODEL_PREFIX = "d"


@dataclass
class SketchDimension:
    """One driving or reference dimension."""

    type: str
    a: dict
    value: float | str
    id: str | None = None
    name: str | None = None
    b: dict | None = None
    driving: bool = True

    def __post_init__(self) -> None:
        self.validate()

    # ------------------------------------------------------------- validation
    def validate(self) -> None:
        if self.type not in DIMENSION_TYPES:
            raise ValidationError(f"Unsupported dimension type: {self.type!r}.")
        if not isinstance(self.a, dict) or not isinstance(self.a.get("entity"), str):
            raise ValidationError("Dimension reference 'a' must name an entity.")
        if self.type in _NEEDS_B and (not isinstance(self.b, dict) or not isinstance(self.b.get("entity"), str)):
            raise ValidationError(f"Dimension type {self.type!r} requires reference 'b'.")
        if not isinstance(self.driving, bool):
            raise ValidationError("Dimension 'driving' must be a boolean.")
        # Value must be a finite number or a parameter expression; validate now.
        self.evaluated_value(lookup=lambda _name: 0.0)  # raises ValidationError if malformed
        if self.name is not None and not identifier(self.name):
            raise ValidationError(f"Invalid dimension name: {self.name!r}.")

    # --------------------------------------------------------------- numeric
    def evaluated_value(self, lookup=lambda _name: 0.0) -> float:
        """Numeric value with parameter expressions resolved (``evaluate``)."""
        if isinstance(self.value, bool):
            raise ValidationError("Dimension value must be a number or expression.")
        if isinstance(self.value, (int, float)):
            value = float(self.value)
            if not math.isfinite(value):
                raise ValidationError("Dimension value must be finite.")
            return value
        if isinstance(self.value, str):
            return evaluate(self.value, lookup)
        raise ValidationError("Dimension value must be a number or expression.")

    # -------------------------------------------------------------- naming
    @property
    def refs(self) -> list[dict]:
        out = [self.a]
        if self.b is not None:
            out.append(self.b)
        return out

    def assign_name(self, taken: set[str] | None = None) -> str:
        """Ensure ``name``; auto-assign the next free ``dN`` model name."""
        if self.name:
            return self.name
        self.name = next_dimension_name(taken or set())
        return self.name

    # ------------------------------------------------------- solver linkage
    def constraint_type(self) -> str:
        return DIMENSION_TO_CONSTRAINT[self.type]

    def to_constraint(self, name: str | None = None) -> dict:
        """Convert to a solver constraint record.

        Driving dimensions reference their own parameter name (so editing the
        parameter re-solves geometry); reference dimensions keep their measured
        value but are non-driving (``driving=False``).
        """
        pname = name or self.name
        constraint: dict = {
            "id": self.id or (pname or "dim"),
            "type": self.constraint_type(),
            "a": self.a,
            "driving": self.driving,
        }
        if self.b is not None:
            constraint["b"] = self.b
        if self.driving and pname:
            constraint["value"] = pname           # link to model parameter dN
        else:
            constraint["value"] = self.value      # reference dim: measure only
        return constraint

    def to_parameter_row(self, name: str | None = None) -> dict | None:
        """Named model parameter row for ``resolve_parameters``; driving only."""
        if not self.driving:
            return None
        pname = name or self.name
        if not pname:
            raise ValidationError("Driving dimension needs a name (dN) for its model parameter.")
        return {"name": pname, "expression": self.value}


def dimension_type_for_placement(
    a: tuple | list,
    b: tuple | list,
    placement: tuple | list | None = None,
    *,
    base: str = "distance",
) -> str:
    """Dimension type follows placement (BUG-1, rule from AXION-SKETCH-ASSEMBLY.md).

    A plain ``distance`` dimension placed mostly horizontally becomes
    ``horizontal``; placed mostly vertically becomes ``vertical``. ``placement``
    is the point where the user drops the dimension; "mostly horizontal" means
    the dimension line's offset from the segment midpoint has |dx| >= |dy|.
    Without ``placement`` (or with a zero offset) the base type is returned
    unchanged. Non-``distance`` bases (angle/radius/diameter/...) always pass
    through. Users never have to pick H/V manually in the common case, but an
    explicit type is still honoured by callers.
    """
    if base != "distance" or placement is None:
        return base
    try:
        mid_x = (float(a[0]) + float(b[0])) / 2.0
        mid_y = (float(a[1]) + float(b[1])) / 2.0
        dx = float(placement[0]) - mid_x
        dy = float(placement[1]) - mid_y
    except (TypeError, ValueError, IndexError):
        return base
    if dx == 0.0 and dy == 0.0:
        return base
    return "horizontal" if abs(dx) >= abs(dy) else "vertical"


def next_dimension_name(taken: set[str], prefix: str = _MODEL_PREFIX) -> str:
    """Lowest free ``dN`` (``d1``, ``d2``, ...) not in ``taken``."""
    index = 1
    while f"{prefix}{index}" in taken:
        index += 1
    return f"{prefix}{index}"


def assign_dimension_names(dimensions: list[SketchDimension]) -> list[SketchDimension]:
    """Assign ``dN`` names to unnamed dimensions, avoiding collisions."""
    taken = {d.name for d in dimensions if d.name}
    for dim in dimensions:
        if not dim.name:
            name = next_dimension_name(taken)
            dim.name = name
            taken.add(name)
    return dimensions


def dimension_parameters(dimensions: list[SketchDimension]) -> list[dict]:
    """Model parameter rows (driving only) for ``solver.resolve_parameters``."""
    assign_dimension_names(dimensions)
    rows: list[dict] = []
    for dim in dimensions:
        row = dim.to_parameter_row()
        if row is not None:
            rows.append(row)
    return rows


def dimension_constraints(dimensions: list[SketchDimension]) -> list[dict]:
    """Solver constraints for all dimensions (driving + reference)."""
    assign_dimension_names(dimensions)
    return [dim.to_constraint() for dim in dimensions]
