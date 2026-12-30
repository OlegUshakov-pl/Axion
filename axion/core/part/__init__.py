"""Part documents: feature history, parameters and rebuild pipeline."""
from __future__ import annotations

from axion.core.part.document import PartDocument
from axion.core.part.feature_objects import (
    ChamferFeature,
    ExtrudeFeature,
    Feature,
    FilletFeature,
    HoleFeature,
    MirrorFeature,
    PatternFeature,
    RevolveFeature,
    ShellFeature,
    feature_from_dict,
)
from axion.core.part.features import (
    FEATURE_TYPES,
    feature_dependencies,
    validate_feature,
    validate_history,
    validate_reorder,
)
from axion.core.part.part_parameters import (
    add_parameter,
    rename_parameter,
    resolve_part_parameters,
    set_parameter,
)
from axion.core.part.rebuild import RebuildResult, rebuild
from axion.core.part.work_features import (
    CENTER_POINT,
    ORIGIN_AXES,
    ORIGIN_PLANES,
    WorkAxis,
    WorkAxisFeature,
    WorkPlane,
    WorkPlaneFeature,
    explicit_frame,
    origin_frames,
    plane_from_face,
)

__all__ = [
    "CENTER_POINT", "ChamferFeature", "ExtrudeFeature", "FEATURE_TYPES", "Feature",
    "FilletFeature", "HoleFeature", "MirrorFeature", "ORIGIN_AXES", "ORIGIN_PLANES", "PartDocument", "PatternFeature",
    "RebuildResult", "RevolveFeature", "ShellFeature", "WorkAxis", "WorkAxisFeature",
    "WorkPlane", "WorkPlaneFeature", "explicit_frame", "feature_from_dict",
    "origin_frames", "plane_from_face", "rebuild", "feature_dependencies",
    "validate_feature", "validate_history", "validate_reorder",
    "resolve_part_parameters", "add_parameter", "set_parameter", "rename_parameter",
]
