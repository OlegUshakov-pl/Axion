"""Sketch DOF + diagnostics (Sprint 1, sections 3.1 / 3.2).

Additive wrapper over :class:`axion.core.sketch.solver.SolveResult`. Maps the
solver's internal status to the section-2.1 / 3.2 vocabulary and exposes the
section-3.1 contract names. Does not mutate geometry or re-run solving.

Sketch status (section 2.1):
``ok | under_constrained | fully_constrained | over_constrained |
conflicting | broken``.

- ``fully_constrained``: converged, ``dof == 0``.
- ``under_constrained``: converged, ``dof > 0``.
- ``over_constrained``: converged but redundant equations remain
  (``redundant_constraints`` non-empty / ``redundant`` count > 0).
- ``conflicting``: not converged, or any ``conflicting_constraints`` with
  residual; conflicting takes precedence over redundant.
- ``broken``: reserved for structurally invalid sketch (caller sets; e.g.
  missing entity / ``face_not_found``); not produced from a solver result.

Section-3.1 solver output names are mirrored here: ``solved_geometry``,
``dof``, ``conflicting_constraints``, ``redundant_constraints``.
UI affordances from section 3.2 (green/amber/red, highlight, one-click
delete/suppress, Browser icon) are frontend; this exposes the data.
"""
from __future__ import annotations

from dataclasses import dataclass, field

OK = "ok"
UNDER_CONSTRAINED = "under_constrained"
FULLY_CONSTRAINED = "fully_constrained"
OVER_CONSTRAINED = "over_constrained"
CONFLICTING = "conflicting"
BROKEN = "broken"

STATUS_VALUES = frozenset({
    OK, UNDER_CONSTRAINED, FULLY_CONSTRAINED, OVER_CONSTRAINED, CONFLICTING, BROKEN,
})

# solver.SolveResult.status -> our vocabulary (precedence applied in diagnostics())
SOLVER_STATUS_MAP = {
    "fully-constrained": FULLY_CONSTRAINED,
    "under-constrained": UNDER_CONSTRAINED,
    "failed-to-converge": CONFLICTING,
    "inactive": UNDER_CONSTRAINED,
}


@dataclass
class SketchDiagnostics:
    """Section-2.1 / 3.1 / 3.2 diagnostic snapshot."""

    status: str
    dof: int
    solved_geometry: list = field(default_factory=list)
    conflicting_constraints: list = field(default_factory=list)
    redundant_constraints: list = field(default_factory=list)
    converged: bool = True
    max_residual: float = 0.0
    equations: int = 0
    rank: int = 0
    # solver-native passthrough
    solver_status: str | None = None

    @property
    def fully_constrained(self) -> bool:
        return self.status == FULLY_CONSTRAINED

    @property
    def has_conflicts(self) -> bool:
        return bool(self.conflicting_constraints) or self.status == CONFLICTING

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "dof": self.dof,
            "solved_geometry": list(self.solved_geometry),
            "conflicting_constraints": list(self.conflicting_constraints),
            "redundant_constraints": list(self.redundant_constraints),
            "converged": self.converged,
            "maxResidual": self.max_residual,
            "equations": self.equations,
            "rank": self.rank,
            "solverStatus": self.solver_status,
        }


def diagnostics(result, *, solved_geometry: list | None = None) -> SketchDiagnostics:
    """Build :class:`SketchDiagnostics` from a solver ``SolveResult``.

    ``solved_geometry`` optionally passes the applied entities; otherwise the
    solver's scalar ``solution`` is used.
    """
    converged = bool(getattr(result, "converged", False))
    dof = int(getattr(result, "degrees_of_freedom", 0) or 0)
    conflicts = list(getattr(result, "conflicts", []) or [])
    redundant_count = int(getattr(result, "redundant_equations", 0) or 0)
    equations = int(getattr(result, "equations", 0) or 0)
    rank = int(getattr(result, "rank", 0) or 0)
    max_residual = float(getattr(result, "max_residual", 0.0) or 0.0)
    solver_status = getattr(result, "status", None)

    # redundant constraints: solver reports count; expose as a list of markers.
    redundant_constraints: list = []
    if redundant_count > 0:
        redundant_constraints = [{"count": redundant_count, "kind": "redundant"}]

    # status precedence: conflicting > over_constrained > fully > under > ok
    if not converged or conflicts:
        status = CONFLICTING
    elif redundant_count > 0:
        status = OVER_CONSTRAINED
    elif converged and dof == 0:
        status = FULLY_CONSTRAINED if equations > 0 else OK
    elif converged and dof > 0:
        status = UNDER_CONSTRAINED
    else:
        status = UNDER_CONSTRAINED

    geometry = solved_geometry if solved_geometry is not None else list(getattr(result, "solution", []) or [])

    return SketchDiagnostics(
        status=status,
        dof=dof,
        solved_geometry=geometry,
        conflicting_constraints=conflicts,
        redundant_constraints=redundant_constraints,
        converged=converged,
        max_residual=max_residual,
        equations=equations,
        rank=rank,
        solver_status=solver_status,
    )
