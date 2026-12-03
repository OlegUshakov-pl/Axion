"""Optional geometry kernel wrapper and headless geometry helpers.

Importing this module never imports CadQuery. Kernel-backed operations fail
with :class:`KernelUnavailable` when the optional engine is not installed, and
all display-mesh helpers work without it.

The import of the legacy ``tools/`` workers is transitional and marked for
removal once those algorithms move into :mod:`axion.core` in Phase 4.
"""
from __future__ import annotations

import importlib
import importlib.util
import sys
from collections.abc import Mapping
from contextlib import contextmanager
from pathlib import Path

from axion.core.document import Document
from axion.core.errors import KernelError, KernelUnavailable

ROOT = Path(__file__).resolve().parents[2]
MAX_POLYLINES = 4096
MAX_POINTS_PER_POLYLINE = 4096

DIRECTIONS = {
    "top": (0, 1),
    "bottom": (0, 1),
    "front": (0, 2),
    "back": (0, 2),
    "right": (1, 2),
    "left": (1, 2),
    "iso": (0, 1),
}


def available() -> bool:
    """Return whether the optional OCCT engine is importable."""
    return importlib.util.find_spec("cadquery") is not None


@contextmanager
def _tools_on_path():
    tools = str(ROOT / "tools")
    sys.path.insert(0, tools)
    try:
        yield
    finally:
        try:
            sys.path.remove(tools)
        except ValueError:
            pass


def _tool(name: str):
    # Transitional: algorithms are moved into axion.core incrementally; see docs/ARCHITECTURE.md.
    with _tools_on_path():
        return importlib.import_module(name)


def _require_kernel() -> None:
    if not available():
        raise KernelUnavailable(
            "Optional OpenCascade engine is not installed. Install requirements-kernel.txt locally."
        )


def rebuild_part(part: object, tolerance: float = 0.1) -> dict:
    """Rebuild a part from its feature list using the optional kernel."""
    _require_kernel()
    if isinstance(part, Document):
        payload = part.to_dict()["data"]
        part = {
            "version": 1,
            "features": payload.get("features", []),
            "sketches": payload.get("sketches", []),
            "parameters": payload.get("parameters", []),
            "workFeatures": payload.get("workFeatures", []),
        }
    if not isinstance(part, Mapping):
        raise KernelError("rebuild_part() expects a part document or a part dict.")
    try:
        return _tool("part_model").rebuild(dict(part), tolerance)
    except KernelUnavailable:
        raise
    except Exception as error:
        raise KernelError((str(error) or type(error).__name__)[:2000]) from error


def _sources(document: Document) -> list:
    if document.document_type == "part":
        return list(document.bodies)
    return list(document.entities)


def _numbers(value: object) -> list:
    if not isinstance(value, list):
        return []
    result = []
    for item in value:
        if isinstance(item, (list, tuple)) and len(item) >= 3:
            try:
                result.append([float(item[0]), float(item[1]), float(item[2])])
            except (TypeError, ValueError):
                continue
    return result[:MAX_POINTS_PER_POLYLINE]


def geometry(document: Document) -> dict:
    """Collect cached display geometry without needing the kernel."""
    if not isinstance(document, Document):
        raise KernelError("geometry() expects an Axion Document.")
    meshes = []
    for index, source in enumerate(_sources(document)):
        if not isinstance(source, Mapping):
            continue
        solid = source.get("solid")
        solid = dict(solid) if isinstance(solid, Mapping) else {}
        cache = solid.get("mesh") if isinstance(solid.get("mesh"), Mapping) else source
        vertices = _numbers(cache.get("vertices"))
        faces = cache.get("faces")
        faces = [list(face) for face in faces if isinstance(face, (list, tuple))] if isinstance(faces, list) else []
        edges = solid.get("edgePolylines")
        edges = edges if isinstance(edges, list) else []
        meshes.append({
            "id": str(source.get("id", f"body-{index}")),
            "provider": solid.get("provider"),
            "volume": solid.get("volume"),
            "vertices": vertices,
            "faces": faces[:MAX_POLYLINES],
            "edges": edges[:MAX_POLYLINES],
        })
    return {
        "document": {"uuid": document.uuid, "name": document.name, "type": document.document_type},
        "bodyCount": len(meshes),
        "meshes": meshes,
    }


def project(document: Document, direction: str = "top") -> dict:
    """Project cached display edges onto a 2D view plane.

    The simple orthographic mapping is intentional: it keeps the endpoint
    available without the kernel and is replaced by OCCT HLR in Phase 4.
    """
    if direction not in DIRECTIONS:
        raise KernelError(f"Unsupported view direction: {direction!r}.")
    first, second = DIRECTIONS[direction]
    polylines = []
    for mesh in geometry(document)["meshes"]:
        candidates = mesh["edges"] or [
            [mesh["vertices"][index] for index in face] + [mesh["vertices"][face[0]]]
            for face in mesh["faces"] if face and all(isinstance(i, int) and i < len(mesh["vertices"]) for i in face)
        ]
        for polyline in candidates[:MAX_POLYLINES]:
            if not isinstance(polyline, list):
                continue
            points = _numbers(polyline)
            if len(points) >= 2:
                polylines.append([[point[first], point[second]] for point in points])
            if len(polylines) >= MAX_POLYLINES:
                break
        if len(polylines) >= MAX_POLYLINES:
            break
    return {"direction": direction, "polylines": polylines}


def section(document: Document, origin: list, normal: list, tolerance: float = 0.1) -> dict:
    """Intersect native bodies with a plane using the optional kernel."""
    _require_kernel()
    inputs = []
    for source in _sources(document):
        if isinstance(source, Mapping) and isinstance(source.get("solid"), Mapping):
            solid = source["solid"]
            if solid.get("provider") == "OCCT" and solid.get("brep"):
                inputs.append(dict(solid))
    if not inputs:
        raise KernelError("The current document has no native B-rep bodies to section.")
    request = {
        "op": "section",
        "inputs": inputs,
        "params": {"origin": origin, "normal": normal},
        "tolerance": tolerance,
    }
    try:
        return _tool("kernel").execute(request)
    except Exception as error:
        raise KernelError((str(error) or type(error).__name__)[:2000]) from error
