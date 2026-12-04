"""Exact B-rep and display mesh abstractions backed by the kernel."""
from __future__ import annotations

from axion.core.geometry.brep import BRepBody, BRepStream, RebuildBody
from axion.core.geometry.mesh import Mesh, Point3

__all__ = ["Mesh", "Point3", "BRepBody", "BRepStream", "RebuildBody"]
