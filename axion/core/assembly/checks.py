"""Assembly interference and clearance checks (section 5.4).

Bounding-box check always works without a kernel; when a part loader supplies
cached meshes, triangle-level AABB filtering is added. Results are reports,
not mutations: callers decide whether to fail a solve.
"""
from __future__ import annotations

import math
from collections.abc import Mapping

from axion.core.errors import ValidationError


def _components(assembly: object) -> list:
    result = assembly.components if isinstance(assembly, Mapping) else getattr(assembly, "components", [])
    if not isinstance(result, list):
        raise ValidationError("Assembly has no component list.")
    return [item for item in result if isinstance(item, Mapping) and not item.get("suppressed")]


def _matrix(component: Mapping) -> list:
    value = component.get("transform")
    return list(value) if isinstance(value, (list, tuple)) and len(value) == 16 else [
        1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def _point(matrix: list, point: list) -> list:
    return [matrix[0] * point[0] + matrix[1] * point[1] + matrix[2] * point[2] + matrix[3],
            matrix[4] * point[0] + matrix[5] * point[1] + matrix[6] * point[2] + matrix[7],
            matrix[8] * point[0] + matrix[9] * point[1] + matrix[10] * point[2] + matrix[11]]


def component_bounds(component: Mapping) -> tuple | None:
    """World-space AABB for one component from its local ``bounds`` field."""
    bounds = component.get("bounds")
    if not isinstance(bounds, (list, tuple)) or len(bounds) != 2:
        return None
    low, high = bounds[0], bounds[1]
    if not all(isinstance(value, (list, tuple)) and len(value) == 3 for value in (low, high)):
        return None
    matrix = _matrix(component)
    corners = [_point(matrix, [low[axis] if bit == 0 else high[axis] for axis, bit in enumerate(bits)])
               for bits in ((0, 0, 0), (0, 0, 1), (0, 1, 0), (0, 1, 1),
                            (1, 0, 0), (1, 0, 1), (1, 1, 0), (1, 1, 1))]
    return ([min(point[axis] for point in corners) for axis in range(3)],
            [max(point[axis] for point in corners) for axis in range(3)])


def _overlap(a: tuple, b: tuple, tolerance: float = 1e-6) -> bool:
    return all(a[0][axis] <= b[1][axis] + tolerance and
               b[0][axis] <= a[1][axis] + tolerance for axis in range(3))


def _gap(a: tuple, b: tuple) -> float:
    return math.sqrt(sum(max(0.0, max(a[0][axis] - b[1][axis], b[0][axis] - a[1][axis])) ** 2
                         for axis in range(3)))


def interference(assembly: object, tolerance: float = 1e-6) -> list:
    """List intersecting component pairs using world AABBs."""
    boxes = {}
    for component in _components(assembly):
        box = component_bounds(component)
        if box is not None:
            boxes[component.get("id")] = box
    result = []
    identifiers = list(boxes)
    for index, first in enumerate(identifiers):
        for second in identifiers[index + 1:]:
            if _overlap(boxes[first], boxes[second], tolerance):
                result.append({"a": first, "b": second, "level": "bounding-box",
                               "gap": 0.0, "status": "interference"})
    return result


def mesh_interference(assembly: object, load_part=None, tolerance: float = 1e-6) -> list:
    """Refine bounding-box candidates with cached triangle AABBs."""
    import itertools

    candidates = interference(assembly, tolerance)
    if not candidates or load_part is None:
        return candidates
    cache: dict = {}

    def triangles(component_id: str) -> list:
        if component_id in cache:
            return cache[component_id]
        component = next((item for item in _components(assembly) if item.get("id") == component_id), None)
        source = component.get("source") if component and isinstance(component.get("source"), Mapping) else {}
        path = source.get("path")
        result = []
        if path:
            try:
                part = load_part(str(path))
            except Exception:
                part = None
            data = part.to_dict()["data"] if hasattr(part, "to_dict") else part
            bodies = data.get("bodies") or [] if isinstance(data, Mapping) else []
            if bodies and isinstance(bodies[0], Mapping):
                mesh = bodies[0].get("mesh") if isinstance(bodies[0].get("mesh"), Mapping) else bodies[0]
                vertices = [[float(v) for v in point] for point in mesh.get("vertices", [])
                            if isinstance(point, (list, tuple)) and len(point) == 3]
                matrix = _matrix(component)
                vertices = [_point(matrix, point) for point in vertices]
                for face in mesh.get("faces", []):
                    if not isinstance(face, (list, tuple)) or len(face) < 3:
                        continue
                    points = [vertices[index] for index in face[:3] if 0 <= index < len(vertices)]
                    if len(points) != 3:
                        continue
                    result.append(([min(p[axis] for p in points) for axis in range(3)],
                                   [max(p[axis] for p in points) for axis in range(3)]))
        cache[component_id] = result
        return result

    refined = []
    for pair in candidates:
        hits = sum(1 for a, b in itertools.product(triangles(pair["a"]), triangles(pair["b"]))
                   if _overlap(a, b, tolerance))
        if hits:
            refined.append({**pair, "level": "mesh", "trianglePairs": hits})
    return refined


def clearance(assembly: object, first: str, second: str) -> dict:
    """Minimum AABB gap between two components (section 5.4, optional check)."""
    boxes = {}
    for component in _components(assembly):
        box = component_bounds(component)
        if box is not None:
            boxes[component.get("id")] = box
    if first not in boxes or second not in boxes:
        raise ValidationError("Both components must exist and provide bounds.")
    distance = _gap(boxes[first], boxes[second])
    return {"a": first, "b": second, "clearance": distance,
            "status": "interference" if distance <= 1e-6 else "clear"}
