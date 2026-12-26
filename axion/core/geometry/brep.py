"""Exact B-rep abstraction (Sprint 2, section 4.1).

Authoritative solid/surface geometry. The concrete implementation is produced
by the optional OCCT kernel (CadQuery); this module defines the interface so
core code does not depend on CadQuery directly. ``KernelUnavailable`` is raised
when the kernel is missing (see ``axion.core.kernel``); a cached ``Mesh`` can be
shown read-only in that case.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from axion.core.geometry.mesh import Mesh, Point3

BRepStream = bytes | str


@runtime_checkable
class BRepBody(Protocol):
    """An exact boundary representation body (solid or surface)."""

    @property
    def kind(self) -> str: ...          # "solid" | "surface" | "compound" ...

    @property
    def is_solid(self) -> bool: ...

    @property
    def volume(self) -> float: ...

    @property
    def surface_area(self) -> float: ...

    def bbox(self) -> tuple[Point3, Point3]: ...

    def mesh(self, tolerance: float = 0.1) -> Mesh: ...

    def to_stream(self) -> BRepStream: ...   # native BREP serialization


@runtime_checkable
class RebuildBody(Protocol):
    """A rebuilt body: authoritative B-rep (if kernel) + cached mesh + ownership."""
    id: str
    name: str
    brep: BRepBody | None       # authoritative; None if kernel missing
    mesh: Mesh                  # cached display mesh
    feature_id: str | None      # owning feature
