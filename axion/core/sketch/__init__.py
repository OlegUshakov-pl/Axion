"""Sketch entities and the bounded planar constraint solver."""
from __future__ import annotations

from axion.core.sketch.dimensions import (
    DIMENSION_TYPES,
    SketchDimension,
    dimension_constraints,
    dimension_parameters,
    next_dimension_name,
)
from axion.core.sketch.entities import Sketch, SketchEntity
from axion.core.sketch.mirror import mirror_entity, mirror_point, mirror_point_about_point
from axion.core.sketch.offset import offset_circle, offset_line, offset_polyline
from axion.core.sketch.plane import PLANE_TYPES, SketchPlane
from axion.core.sketch.projected import PROJECTED_KINDS, ProjectedEntity
from axion.core.sketch.profile import (
    ProfileError,
    ProfileLoop,
    ProfileValidation,
    validate_profile,
)
from axion.core.sketch.session import MODEL, SKETCH, SketchSession

__all__ = [
    "Sketch", "SketchEntity", "SketchSession", "MODEL", "SKETCH",
    "ProfileError", "ProfileLoop", "ProfileValidation", "validate_profile",
    "SketchDimension", "DIMENSION_TYPES", "next_dimension_name",
    "dimension_parameters", "dimension_constraints",
    "offset_line", "offset_circle", "offset_polyline",
    "mirror_point", "mirror_point_about_point", "mirror_entity",
    "SketchPlane", "PLANE_TYPES", "ProjectedEntity", "PROJECTED_KINDS",
]
