"""Feature history model and pure-Python validation.

The actual OCCT geometry rebuild is delegated to the optional kernel (see
:func:`axion.core.part.rebuild.rebuild`); this module only validates and
classifies feature records so history handling is testable without a kernel.
"""
from __future__ import annotations

from collections.abc import Mapping

from axion.core.errors import ValidationError

FEATURE_TYPES = frozenset({
    "box", "extrude", "cut", "revolve", "sweep", "loft", "hole",
    "pattern", "mirror", "fillet", "chamfer", "shell",
    "sketch", "workplane", "workaxis",
})
CONSTRUCTION_FEATURES = frozenset({"sketch", "workplane", "workaxis"})
BOOLEAN_OPERATIONS = frozenset({"new", "join", "cut", "intersect"})
MAX_FEATURES = 512

FEATURE_VERSION = 1


def validate_feature(feature: object, index: int = 0) -> dict:
    """Validate one feature record; raise :class:`ValidationError`."""
    if hasattr(feature, "to_dict") and not isinstance(feature, Mapping):
        feature = feature.to_dict()
    if not isinstance(feature, Mapping):
        raise ValidationError(f"features[{index}] must be an object.")
    feature = dict(feature)
    feature_id = feature.get("id")
    if not isinstance(feature_id, str) or not feature_id:
        raise ValidationError(f"features[{index}].id must be a non-empty string.")
    kind = feature.get("type")
    if not isinstance(kind, str):
        raise ValidationError(f"features[{index}].type must be a string.")
    if kind not in FEATURE_TYPES:
        raise ValidationError(f"Unsupported feature type: {kind!r}.")
    if "suppressed" in feature and not isinstance(feature["suppressed"], bool):
        raise ValidationError(f"features[{index}].suppressed must be a boolean.")
    if "params" in feature and not isinstance(feature["params"], Mapping):
        raise ValidationError(f"features[{index}].params must be an object.")
    params = feature.get("params", {})
    operation = params.get("operation")
    if operation is not None and operation not in BOOLEAN_OPERATIONS:
        raise ValidationError(f"features[{index}].params.operation must be one of {sorted(BOOLEAN_OPERATIONS)}.")
    return dict(feature)


def validate_history(features: object, rollback_index: int | None = None) -> list:
    """Validate a feature list and optional rollback marker."""
    if not isinstance(features, list):
        raise ValidationError("features must be a list.")
    if len(features) > MAX_FEATURES:
        raise ValidationError(f"A part accepts at most {MAX_FEATURES} features.")
    seen: set[str] = set()
    result = []
    for index, feature in enumerate(features):
        record = validate_feature(feature, index)
        if record["id"] in seen:
            raise ValidationError(f"Duplicate feature id: {record['id']}.")
        seen.add(record["id"])
        result.append(record)
    if rollback_index is not None:
        if isinstance(rollback_index, bool) or not isinstance(rollback_index, int):
            raise ValidationError("rollbackIndex must be an integer or null.")
        if not 0 <= rollback_index <= len(result):
            raise ValidationError("rollbackIndex is out of range.")
    return result


def is_construction(feature: Mapping) -> bool:
    return feature.get("type") in CONSTRUCTION_FEATURES
