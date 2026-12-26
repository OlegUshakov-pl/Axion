"""Phase-1 rigid-body assembly solver (section 5.1).

Deterministic least-squares solve of component transforms from constraints.
Each component has six degrees of freedom (translation XYZ + small rotations
about XYZ). Grounded/suppressed components are never moved. The solver works
pure Python: no CadQuery and no browser dependency.

Constraint geometry uses simple local references:

    {"component": "pin", "point": [x, y, z], "axis": [x, y, z], "normal": [x, y, z]}

``world`` references may be used instead of ``component`` for datums.
Supported types: coincident, mate, flush, concentric, angle, distance,
tangent, fixed (plus legacy aliases fastened/fixed-entity/coaxial/plane-mate).
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import ValidationError

SOLVER_TYPES = frozenset({
    "coincident", "mate", "flush", "concentric", "angle", "distance",
    "tangent", "fixed", "fastened", "fixed-entity", "coaxial", "plane-mate",
})
MAX_COMPONENTS = 256
MAX_CONSTRAINTS = 256
IDENTITY = (1.0, 0.0, 0.0, 0.0,
            0.0, 1.0, 0.0, 0.0,
            0.0, 0.0, 1.0, 0.0,
            0.0, 0.0, 0.0, 1.0)


@dataclass
class SolveResult:
    """Result of one assembly solve; never partially mutates the document."""

    transforms: dict = field(default_factory=dict)
    dof_per_component: dict = field(default_factory=dict)
    status: str = "inactive"       # inactive | ok | under-constrained | failed
    conflicting_constraints: list = field(default_factory=list)
    redundant_constraints: list = field(default_factory=list)
    max_residual: float = 0.0
    iterations: int = 0
    error: str | None = None

    def to_dict(self) -> dict:
        return {
            "transforms": {key: list(value) for key, value in self.transforms.items()},
            "dofPerComponent": dict(self.dof_per_component),
            "status": self.status,
            "conflictingConstraints": list(self.conflicting_constraints),
            "redundantConstraints": list(self.redundant_constraints),
            "maxResidual": self.max_residual,
            "iterations": self.iterations,
            "error": self.error,
        }


def _vec(value, label: str, default: list | None = None) -> list:
    if value is None and default is not None:
        return list(default)
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ValidationError(f"{label} must be a 3-vector.")
    try:
        result = [float(component) for component in value]
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{label} must contain numbers.") from error
    if any(not math.isfinite(component) for component in result):
        raise ValidationError(f"{label} must be finite.")
    return result


def _mat(value: object, label: str) -> list:
    if value is None:
        return list(IDENTITY)
    if not isinstance(value, (list, tuple)) or len(value) != 16:
        raise ValidationError(f"{label} must be a 4x4 matrix.")
    try:
        matrix = [float(component) for component in value]
    except (TypeError, ValueError) as error:
        raise ValidationError(f"{label} must contain numbers.") from error
    if any(not math.isfinite(component) for component in matrix):
        raise ValidationError(f"{label} must be finite.")
    return matrix


def _mul(a: list, b: list) -> list:
    return [
        a[0] * b[0] + a[1] * b[4] + a[2] * b[8] + a[3] * b[12],
        a[0] * b[1] + a[1] * b[5] + a[2] * b[9] + a[3] * b[13],
        a[0] * b[2] + a[1] * b[6] + a[2] * b[10] + a[3] * b[14],
        a[0] * b[3] + a[1] * b[7] + a[2] * b[11] + a[3] * b[15],
        a[4] * b[0] + a[5] * b[4] + a[6] * b[8] + a[7] * b[12],
        a[4] * b[1] + a[5] * b[5] + a[6] * b[9] + a[7] * b[13],
        a[4] * b[2] + a[5] * b[6] + a[6] * b[10] + a[7] * b[15],
        a[4] * b[3] + a[5] * b[7] + a[6] * b[11] + a[7] * b[15],
        a[8] * b[0] + a[9] * b[4] + a[10] * b[8] + a[11] * b[12],
        a[8] * b[1] + a[9] * b[5] + a[10] * b[9] + a[11] * b[13],
        a[8] * b[2] + a[9] * b[6] + a[10] * b[10] + a[11] * b[14],
        a[8] * b[3] + a[9] * b[7] + a[10] * b[11] + a[11] * b[15],
        a[12] * b[0] + a[13] * b[4] + a[14] * b[8] + a[15] * b[12],
        a[12] * b[1] + a[13] * b[5] + a[14] * b[9] + a[15] * b[13],
        a[12] * b[2] + a[13] * b[6] + a[14] * b[8 + 2] + a[15] * b[14],
        a[12] * b[3] + a[13] * b[7] + a[14] * b[11] + a[15] * b[15],
    ]


def _point(matrix: list, point: list) -> list:
    return [
        matrix[0] * point[0] + matrix[1] * point[1] + matrix[2] * point[2] + matrix[3],
        matrix[4] * point[0] + matrix[5] * point[1] + matrix[6] * point[2] + matrix[7],
        matrix[8] * point[0] + matrix[9] * point[1] + matrix[10] * point[2] + matrix[11],
    ]


def _direction(matrix: list, vector: list) -> list:
    result = [
        matrix[0] * vector[0] + matrix[1] * vector[1] + matrix[2] * vector[2],
        matrix[4] * vector[0] + matrix[5] * vector[1] + matrix[6] * vector[2],
        matrix[8] * vector[0] + matrix[9] * vector[1] + matrix[10] * vector[2],
    ]
    return _norm(result)


def _norm(value: list) -> list:
    length = math.sqrt(sum(component * component for component in value))
    return [component / length for component in value] if length > 1e-12 else [0.0, 0.0, 0.0]


def _sub(a: list, b: list) -> list:
    return [a[index] - b[index] for index in range(3)]


def _dot(a: list, b: list) -> float:
    return sum(a[index] * b[index] for index in range(3))


def _cross(a: list, b: list) -> list:
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _pose(delta: list) -> list:
    """Small-angle translation + rotation vector -> row-major 4x4 matrix."""
    rx, ry, rz = delta[3:]
    angle = math.sqrt(_dot([rx, ry, rz], [rx, ry, rz]))
    if angle < 1e-15:
        rotation = IDENTITY[:]
    else:
        axis = [rx / angle, ry / angle, rz / angle]
        c, s, t = math.cos(angle), math.sin(angle), 1.0 - math.cos(angle)
        x, y, z = axis
        rotation = [
            t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0.0,
            t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0.0,
            t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0.0,
            0.0, 0.0, 0.0, 1.0,
        ]
    result = _mul(rotation, IDENTITY)
    result[3], result[7], result[11] = delta[0], delta[1], delta[2]
    return result


def _components(assembly: object) -> dict:
    components = assembly.get("components", []) if isinstance(assembly, Mapping) else getattr(assembly, "components", [])
    if not isinstance(components, list) or len(components) > MAX_COMPONENTS:
        raise ValidationError("Assembly has too many components.")
    result = {}
    for component in components:
        if not isinstance(component, Mapping):
            continue
        identifier = component.get("id")
        if not isinstance(identifier, str) or not identifier:
            raise ValidationError("Every component needs a non-empty id.")
        result[identifier] = {
            "grounded": bool(component.get("grounded", False)),
            "suppressed": bool(component.get("suppressed", False)),
            "initial": _mat(component.get("transform"), "component.transform"),
        }
    return result


def _constraints(assembly: object) -> list:
    constraints = assembly.get("constraints", []) if isinstance(assembly, Mapping) else getattr(assembly, "constraints", [])
    if not isinstance(constraints, list) or len(constraints) > MAX_CONSTRAINTS:
        raise ValidationError("Assembly has too many constraints.")
    result = []
    for constraint in constraints:
        if not isinstance(constraint, Mapping):
            continue
        kind = str(constraint.get("type", "")).lower()
        if kind not in SOLVER_TYPES:
            continue
        if constraint.get("suppressed"):
            continue
        result.append(dict(constraint))
    return result


def _reference(ref: object) -> dict:
    if not isinstance(ref, Mapping):
        raise ValidationError("Constraint reference must be an object.")
    component = ref.get("component", ref.get("componentId", ref.get("entity")))
    if isinstance(component, str) and component.upper() == "WORLD":
        component = None
    return {
        "component": component if isinstance(component, str) else None,
        "point": _vec(ref.get("point"), "reference.point", [0.0, 0.0, 0.0]),
        "axis": _vec(ref.get("axis"), "reference.axis", [0.0, 0.0, 1.0]),
        "normal": _vec(ref.get("normal"), "reference.normal", [0.0, 0.0, 1.0]),
    }


def _place(ref: dict, matrices: dict) -> tuple:
    matrix = matrices.get(ref["component"], IDENTITY)
    return _point(matrix, ref["point"]), _direction(matrix, ref["axis"]), _direction(matrix, ref["normal"])


def _residual(constraint: dict, matrices: dict) -> list:
    kind = str(constraint["type"]).lower()
    a = _reference(constraint.get("a"))
    b = _reference(constraint.get("b", constraint.get("a")))
    pa, aa, na = _place(a, matrices)
    pb, ab, nb = _place(b, matrices)
    separation = _sub(pa, pb)
    value = constraint.get("value")
    if value is not None:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValidationError("Assembly constraint value must be a number.")
        value = float(value)
    if kind in ("fixed", "fixed-entity"):
        return list(separation) + list(_sub(na, nb))
    if kind == "coincident":
        return list(separation)
    if kind in ("mate", "plane-mate"):
        return list(separation) + list(_sub(na, nb))
    if kind == "flush":
        return list(separation) + list(_sub(na, nb)) if value else list(_cross(na, nb))
    if kind in ("concentric", "coaxial"):
        return list(_cross(aa, ab)) + list(_sub(_sub(pa, pb),
                                                [ab[index] * _dot(_sub(pa, pb), ab) for index in range(3)]))
    if kind == "distance":
        target = value if value is not None else 0.0
        return [math.sqrt(_dot(separation, separation)) - target]
    if kind == "angle":
        target = math.cos(math.radians(value if value is not None else 0.0))
        return [_dot(na, nb) - target]
    if kind == "tangent":
        radius = value if value is not None else 0.0
        return [math.sqrt(_dot(separation, separation)) - radius]
    if kind in ("fastened",):
        return list(separation) + list(_sub(na, nb)) + list(_cross(aa, ab))
    raise ValidationError(f"Unsupported assembly constraint type: {kind!r}.")


def _jacobian(function, x: list, residual: list) -> list:
    result = [[] for _ in residual]
    for column in range(len(x)):
        h = 1e-5 * max(1.0, abs(x[column]))
        plus = list(x)
        minus = list(x)
        plus[column] += h
        minus[column] -= h
        rp, rm = function(plus), function(minus)
        for row in range(len(residual)):
            result[row].append((rp[row] - rm[row]) / (2.0 * h))
    return result


def _rank(matrix: list, columns: int) -> int:
    rows = [list(row) for row in matrix]
    rank = 0
    for column in range(columns):
        pivot = next((index for index in range(rank, len(rows)) if abs(rows[index][column]) > 1e-7), None)
        if pivot is None:
            continue
        rows[rank], rows[pivot] = rows[pivot], rows[rank]
        scale = rows[rank][column]
        rows[rank] = [component / scale for component in rows[rank]]
        for index in range(rank + 1, len(rows)):
            factor = rows[index][column]
            rows[index] = [rows[index][c] - factor * rows[rank][c] for c in range(columns)]
        rank += 1
    return rank


def _linear(a: list, b: list) -> list | None:
    size = len(b)
    matrix = [list(row) + [b[index]] for index, row in enumerate(a)]
    for column in range(size):
        pivot = next((index for index in range(column, size) if abs(matrix[index][column]) > 1e-12), None)
        if pivot is None:
            return None
        matrix[column], matrix[pivot] = matrix[pivot], matrix[column]
        scale = matrix[column][column]
        matrix[column] = [component / scale for component in matrix[column]]
        for index in range(size):
            if index == column:
                continue
            factor = matrix[index][column]
            matrix[index] = [matrix[index][c] - factor * matrix[column][c] for c in range(size + 1)]
    return [matrix[index][size] for index in range(size)]


def solve(assembly: object, initial: dict | None = None,
          tolerance: float = 1e-4, max_iterations: int = 100) -> SolveResult:
    """Solve component transforms; returns a report and never mutates input.

    On failure the initial transforms are returned unchanged, constraints are
    listed as conflicting, and ``status='failed'`` (section 5.1).
    """
    if not 1e-9 <= tolerance <= 1.0:
        raise ValidationError("Solver tolerance is out of range.")
    if not 0 <= max_iterations <= 1000:
        raise ValidationError("Solver iteration limit is out of range.")
    components = _components(assembly)
    constraints = _constraints(assembly)
    names = [identifier for identifier, item in components.items()
             if not item["grounded"] and not item["suppressed"]]
    fixed = {identifier: item["initial"] for identifier, item in components.items()
             if item["grounded"] or item["suppressed"]}
    matrices = dict(fixed)
    for identifier in names:
        matrix = initial.get(identifier) if initial is not None else None
        matrices[identifier] = _mat(matrix, "initial transform")
    if not constraints or not names:
        conflicts = []
        for constraint in constraints:
            try:
                magnitude = max((abs(component) for component in _residual(constraint, matrices)), default=0.0)
            except ValidationError as error_:
                conflicts.append({"id": constraint.get("id"), "type": constraint.get("type"),
                                  "error": str(error_)})
                continue
            if magnitude > tolerance:
                conflicts.append({"id": constraint.get("id"), "type": constraint.get("type"),
                                  "residual": magnitude})
        return SolveResult(transforms={key: list(value) for key, value in matrices.items()},
                           dof_per_component={key: (0 if key in fixed else 6) for key in components},
                           status="inactive", conflicting_constraints=conflicts,
                           max_residual=max((item.get("residual", 0.0) for item in conflicts), default=0.0))

    def residual_at(x: list) -> list:
        current = dict(matrices)
        for index, identifier in enumerate(names):
            current[identifier] = _pose(list(x[index * 6:(index + 1) * 6]))
        return [component for constraint in constraints
                for component in _residual(constraint, current)]

    def matrices_at(x: list) -> dict:
        current = dict(matrices)
        for index, identifier in enumerate(names):
            current[identifier] = _pose(list(x[index * 6:(index + 1) * 6]))
        return current

    x = [0.0] * (len(names) * 6)
    residual = residual_at(x)
    error = math.sqrt(_dot(residual, residual))
    iterations = 0
    lambda_ = 1e-3
    while iterations < max_iterations and error > tolerance:
        jacobian = _jacobian(residual_at, x, residual)
        count = len(x)
        a = [[0.0] * count for _ in range(count)]
        b = [0.0] * count
        for row, values in enumerate(jacobian):
            for u in range(count):
                b[u] -= values[u] * residual[row]
                for v in range(count):
                    a[u][v] += values[u] * values[v]
        for index in range(count):
            a[index][index] += lambda_ * (a[index][index] + 1e-3)
        step = _linear(a, b)
        if step is None:
            break
        candidate = [x[index] + step[index] for index in range(count)]
        try:
            next_residual = residual_at(candidate)
            next_error = math.sqrt(_dot(next_residual, next_residual))
        except (ValidationError, ValueError, OverflowError):
            next_error = math.inf
        if next_error < error:
            x, residual, error = candidate, next_residual, next_error
            lambda_ = max(1e-12, lambda_ / 3.0)
        else:
            lambda_ = min(1e12, lambda_ * 10.0)
        iterations += 1

    result = matrices_at(x)
    rank = _rank(_jacobian(residual_at, x, residual), len(x))
    conflicts = []
    for constraint in constraints:
        try:
            local = _residual(constraint, result)
            magnitude = max((abs(component) for component in local), default=0.0)
        except ValidationError as error_:
            magnitude = math.inf
            constraint_error = str(error_)
        else:
            constraint_error = None
        if magnitude > tolerance:
            conflicts.append({"id": constraint.get("id"), "type": constraint.get("type"),
                              "residual": magnitude if math.isfinite(magnitude) else None,
                              "error": constraint_error})
    if error > tolerance:
        return SolveResult(
            transforms={key: list(fixed.get(key, item["initial"])) for key, item in components.items()},
            dof_per_component={key: (0 if key in fixed else 6) for key in components},
            status="failed", conflicting_constraints=conflicts,
            max_residual=error, iterations=iterations,
            error="Assembly constraints could not be satisfied; previous transforms kept.",
        )
    return SolveResult(
        transforms={key: list(value) for key, value in result.items()},
        dof_per_component={key: (0 if key in fixed else 6 - (rank // max(1, len(names)))) for key in components},
        status="ok" if rank >= len(x) else "under-constrained",
        conflicting_constraints=conflicts,
        redundant_constraints=[],
        max_residual=error, iterations=iterations,
    )
