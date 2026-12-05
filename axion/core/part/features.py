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


REF_KEYS = frozenset({
    "sketch", "sketchId", "sketch_id", "pathSketch", "sourceSketch",
    "body", "target", "source", "feature", "workplane", "workPlane",
    "axis", "plane", "toFace", "toVertex", "to_face", "to_vertex",
})


def feature_dependencies(feature: Mapping) -> set[str]:
    """Feature ids referenced by one feature record (best-effort, pure Python)."""
    if hasattr(feature, "to_dict") and not isinstance(feature, Mapping):
        feature = feature.to_dict()
    if not isinstance(feature, Mapping):
        return set()
    result: set[str] = set()
    direct = feature.get("sketch_id")
    if isinstance(direct, str) and direct:
        result.add(direct)
    params = feature.get("params")
    if not isinstance(params, Mapping):
        return result

    def collect(value) -> None:
        if isinstance(value, Mapping):
            for key, item in value.items():
                if key in REF_KEYS:
                    reference = item.get("id") if isinstance(item, Mapping) else item
                    if isinstance(reference, str) and reference:
                        result.add(reference)
                collect(item)
        elif isinstance(value, list):
            for item in value:
                collect(item)

    collect(params)
    return result


def validate_reorder(features: object, from_index: int, to_index: int) -> list:
    """Return the reordered feature list or raise on an illegal move.

    A feature may not move before any feature it depends on (sketch, body,
    feature tool, work plane/axis). The caller must not mutate its history on
    rejection (section 4.3).
    """
    records = validate_history(features)
    count = len(records)
    if isinstance(from_index, bool) or not isinstance(from_index, int) or not 0 <= from_index < count:
        raise ValidationError("fromIndex is out of range.")
    if isinstance(to_index, bool) or not isinstance(to_index, int) or not 0 <= to_index < count:
        raise ValidationError("toIndex is out of range.")
    if from_index == to_index:
        return records
    moved = records[from_index]
    ids = [item["id"] for item in records]
    positions = {identifier: index for index, identifier in enumerate(ids)}
    for dependency in sorted(feature_dependencies(moved)):
        if dependency not in positions:
            continue
        if positions[dependency] >= to_index:
            raise ValidationError(
                f"Cannot move {moved['id']} before {dependency}: the feature depends on it."
            )
    # A feature that later features depend on may not move after them.
    for index, item in enumerate(records):
        if index == from_index:
            continue
        if moved["id"] in feature_dependencies(item) and index <= to_index:
            raise ValidationError(
                f"Cannot move {moved['id']} after {item['id']}: that feature depends on it."
            )
    result = list(records)
    result.insert(to_index, result.pop(from_index))
    return result
