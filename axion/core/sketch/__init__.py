"""Sketch entities and the bounded planar constraint solver."""
from __future__ import annotations

from axion.core.sketch.dimensions import (
    DIMENSION_TYPES,
    SketchDimension,
    dimension_constraints,
    dimension_parameters,
    dimension_type_for_placement,
    next_dimension_name,
)
from axion.core.sketch.diagnostics import (
    BROKEN,
    CONFLICTING,
    FULLY_CONSTRAINED,
    OK,
    OVER_CONSTRAINED,
    UNDER_CONSTRAINED,
    SketchDiagnostics,
    diagnostics,
)
from axion.core.sketch.entities import Sketch, SketchEntity
from axion.core.sketch.extend import extend_line, extend_line_to_point
from axion.core.sketch.fillet_chamfer import chamfer_corner, fillet_corner
from axion.core.sketch.mirror import mirror_entity, mirror_point, mirror_point_about_point
from axion.core.sketch.offset import offset_circle, offset_line, offset_polyline
from axion.core.sketch.pattern import pattern_circular, pattern_linear
from axion.core.sketch.trim import (
    split_line,
    split_line_at_point,
    split_polyline_at_cutters,
    trim_line,
    trim_line_by_cutters,
)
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
    "dimension_parameters", "dimension_constraints", "dimension_type_for_placement",
    "offset_line", "offset_circle", "offset_polyline",
    "mirror_point", "mirror_point_about_point", "mirror_entity",
    "SketchPlane", "PLANE_TYPES", "ProjectedEntity", "PROJECTED_KINDS",
    "extend_line", "extend_line_to_point",
    "fillet_corner", "chamfer_corner",
    "pattern_linear", "pattern_circular",
    "split_line", "split_line_at_point", "split_polyline_at_cutters",
    "trim_line", "trim_line_by_cutters",
    "SketchDiagnostics", "diagnostics",
    "OK", "UNDER_CONSTRAINED", "FULLY_CONSTRAINED", "OVER_CONSTRAINED", "CONFLICTING", "BROKEN",
]
