"""Assembly document operations (section 5.2).

Pure-Python, no kernel and no browser: insert, ground, move/rotate within
remaining DOF, replace, broken-link recovery and subassembly bookkeeping.
"""
from __future__ import annotations

import math
from collections.abc import Mapping
from pathlib import Path

from axion.core.assembly.solver import IDENTITY, solve
from axion.core.errors import ValidationError

MAX_COMPONENTS = 1024


def _components(document) -> list:
    result = document.components if isinstance(document, Mapping) else getattr(document, "components", None)
    if not isinstance(result, list):
        raise ValidationError("Assembly has no component list.")
    return result


def _constraints(document) -> list:
    result = document.constraints if isinstance(document, Mapping) else getattr(document, "constraints", None)
    if not isinstance(result, list):
        raise ValidationError("Assembly has no constraint list.")
    return result


def _relative(path: str, index: int) -> str:
    if not isinstance(path, str) or not path.strip():
        raise ValidationError("Component path must be a non-empty string.")
    candidate = Path(path.replace("\\", "/"))
    if candidate.is_absolute() or ".." in candidate.parts:
        raise ValidationError(f"Component path must stay inside the assembly folder: {path!r}.")
    return candidate.as_posix()


def insert_component(document, identifier: str, path: str | None = None,
                     name: str | None = None, transform: list | None = None,
                     source_type: str = "part", uuid: str | None = None,
                     grounded: bool | None = None) -> dict:
    """Insert a component by reference; first component is grounded by default."""
    components = _components(document)
    if len(components) >= MAX_COMPONENTS:
        raise ValidationError("Assembly component limit reached.")
    if not isinstance(identifier, str) or not identifier:
        raise ValidationError("Component id must be a non-empty string.")
    if any(isinstance(item, Mapping) and item.get("id") == identifier for item in components):
        raise ValidationError(f"Duplicate component id: {identifier!r}.")
    if source_type not in ("part", "assembly"):
        raise ValidationError("Component source type must be 'part' or 'assembly'.")
    component = {
        "id": identifier,
        "name": name or identifier,
        "source": {"type": source_type,
                   **({"path": _relative(path, len(components))} if path else {}),
                   **({"uuid": uuid} if uuid else {})},
        "transform": list(transform or IDENTITY),
        "grounded": bool(components) is False if grounded is None else bool(grounded),
        "suppressed": False,
        "status": "ok",
    }
    components.append(component)
    return component


def set_ground(document, identifier: str, grounded: bool = True) -> None:
    for component in _components(document):
        if isinstance(component, Mapping) and component.get("id") == identifier:
            component["grounded"] = bool(grounded)
            return
    raise ValidationError(f"Unknown component: {identifier!r}.")


def solve_assembly(document, **options):
    """Solve constraints, cache resulting transforms and return the report."""
    report = solve(document, **options)
    if report.status != "failed":
        for component in _components(document):
            if not isinstance(component, Mapping):
                continue
            transform = report.transforms.get(component.get("id"))
            if transform is not None:
                component["transform"] = list(transform)
                component["status"] = "ok"
    else:
        for component in _components(document):
            if isinstance(component, Mapping) and any(
                    item.get("id") == component.get("id") for item in report.conflicting_constraints):
                component["status"] = "failed"
    result = report.to_dict()
    if hasattr(document, "solve_report"):
        document.solve_report = result
    return result


def _dof(document, identifier: str) -> int:
    report = getattr(document, "solve_report", None)
    if not isinstance(report, Mapping):
        return 6
    dof = report.get("dofPerComponent", {})
    if not isinstance(dof, Mapping):
        return 6
    value = dof.get(identifier)
    return int(value) if isinstance(value, (int, float)) else 6


def move_component(document, identifier: str, transform: list, force: bool = False) -> None:
    """Apply a transform unless the component is grounded or fully constrained."""
    component = next((item for item in _components(document)
                      if isinstance(item, Mapping) and item.get("id") == identifier), None)
    if component is None:
        raise ValidationError(f"Unknown component: {identifier!r}.")
    dof = _dof(document, identifier)
    if component.get("grounded"):
        raise ValidationError(f"{identifier} is grounded; unground it before moving.")
    if dof <= 0 and not force:
        raise ValidationError(f"{identifier} is fully constrained and cannot be moved.")
    from axion.core.assembly.solver import _mat
    component["transform"] = _mat(transform, "component.transform")
    component["status"] = "ok"


def rotate_component(document, identifier: str, axis: list, angle: float, force: bool = False) -> None:
    component = next((item for item in _components(document)
                      if isinstance(item, Mapping) and item.get("id") == identifier), None)
    if component is None:
        raise ValidationError(f"Unknown component: {identifier!r}.")
    dof = _dof(document, identifier)
    if component.get("grounded"):
        raise ValidationError(f"{identifier} is grounded; unground it before rotating.")
    if dof <= 0 and not force:
        raise ValidationError(f"{identifier} is fully constrained and cannot be rotated.")
    if not isinstance(axis, (list, tuple)) or len(axis) != 3:
        raise ValidationError("Rotation axis must be a 3-vector.")
    length = math.sqrt(sum(float(value) ** 2 for value in axis))
    if length < 1e-12:
        raise ValidationError("Rotation axis must be nonzero.")
    unit = [float(value) / length for value in axis]
    radians = math.radians(float(angle))
    c, s, t = math.cos(radians), math.sin(radians), 1.0 - math.cos(radians)
    x, y, z = unit
    rotation = [
        t * x * x + c, t * x * y - s * z, t * x * z + s * y, 0.0,
        t * x * y + s * z, t * y * y + c, t * y * z - s * x, 0.0,
        t * x * z - s * y, t * y * z + s * x, t * z * z + c, 0.0,
        0.0, 0.0, 0.0, 1.0,
    ]
    from axion.core.assembly.solver import _mat
    current = _mat(component.get("transform"), "component.transform")
    # Rotate the 3x3 basis only; keep the existing translation untouched.
    for column in range(3):
        values = [current[row * 4 + column] for row in range(3)]
        for row in range(3):
            current[row * 4 + column] = sum(rotation[row * 4 + k] * values[k] for k in range(3))
    component["transform"] = current
    component["status"] = "ok"


def replace_component(document, identifier: str, path: str,
                      name: str | None = None, source_type: str = "part") -> dict:
    """Replace a linked part; drop constraints whose refs no longer resolve."""
    component = next((item for item in _components(document)
                      if isinstance(item, Mapping) and item.get("id") == identifier), None)
    if component is None:
        raise ValidationError(f"Unknown component: {identifier!r}.")
    previous_name = component.get("name")
    component["source"] = {"type": source_type, "path": _relative(path, 0)}
    component["name"] = name or previous_name or identifier
    component["status"] = "ok"
    dropped = []
    for constraint in _constraints(document):
        if not isinstance(constraint, Mapping):
            continue
        for key in ("a", "b", "c"):
            ref = constraint.get(key)
            if isinstance(ref, Mapping) and ref.get("component") == identifier and ref.get("entity"):
                dropped.append({"id": constraint.get("id"), "ref": key, "entity": ref.get("entity")})
    for entry in dropped:
        for constraint in _constraints(document):
            if isinstance(constraint, Mapping) and constraint.get("id") == entry["id"]:
                constraint["status"] = "broken_ref"
    return {"component": identifier, "dropped": dropped,
            "kept": [c.get("id") for c in _constraints(document)
                     if isinstance(c, Mapping) and c.get("status") != "broken_ref"]}


def broken_links(document, base_dir: str | Path) -> list:
    base = Path(base_dir).expanduser().resolve()
    result = []
    for component in _components(document):
        if not isinstance(component, Mapping):
            continue
        source = component.get("source") if isinstance(component.get("source"), Mapping) else {}
        path = source.get("path")
        if not path:
            continue
        resolved = (base / path).resolve()
        if not resolved.is_file():
            result.append({"id": component.get("id"), "path": path,
                           "resolved": str(resolved), "status": "broken_link"})
            component["status"] = "broken_link"
    return result


def find_file(document, identifier: str, path: str, base_dir: str | Path) -> None:
    """Repair a broken link with a new relative POSIX path."""
    component = next((item for item in _components(document)
                      if isinstance(item, Mapping) and item.get("id") == identifier), None)
    if component is None:
        raise ValidationError(f"Unknown component: {identifier!r}.")
    relative = _relative(path, 0)
    if not (Path(base_dir).expanduser().resolve() / relative).is_file():
        raise ValidationError(f"The replacement file does not exist: {relative!r}.")
    source = component.get("source") if isinstance(component.get("source"), Mapping) else {}
    source["path"] = relative
    component["source"] = source
    component["status"] = "ok"


def subassemblies(document) -> list:
    """Components that reference another .axasm (constraints stay local)."""
    result = []
    for component in _components(document):
        if not isinstance(component, Mapping):
            continue
        source = component.get("source") if isinstance(component.get("source"), Mapping) else {}
        if source.get("type") == "assembly" or str(source.get("path", "")).endswith(".axasm"):
            result.append({"id": component.get("id"), "path": source.get("path"),
                           "grounded": bool(component.get("grounded"))})
    return result
