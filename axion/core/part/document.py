"""Part documents: feature history, sketches, parameters and cached bodies."""
from __future__ import annotations

from collections.abc import Mapping

from axion.core.document import (
    Document,
    check_records,
    dict_field,
    list_field,
)
from axion.core.errors import ValidationError

MAX_FEATURES = 512
MAX_SKETCHES = 64
MAX_PARAMETERS = 256
MAX_BODIES = 256
MAX_WORK_FEATURES = 128


class PartDocument(Document):
    """A parametric part with an editable feature history."""

    document_type = "part"
    extension = ".axprt"

    def __init__(
        self,
        name: str = "Untitled",
        units: str = "mm",
        metadata: Mapping | None = None,
        uuid: str | None = None,
        schema_version: int = 1,
        created: str | None = None,
        modified: str | None = None,
        thumbnail: bytes | None = None,
        features: list | None = None,
        sketches: list | None = None,
        parameters: list | None = None,
        bodies: list | None = None,
        work_features: list | None = None,
        source_document: dict | None = None,
        camera: dict | None = None,
        legacy: dict | None = None,
    ) -> None:
        super().__init__(
            name=name, units=units, metadata=metadata, uuid=uuid,
            schema_version=schema_version, created=created, modified=modified,
            thumbnail=thumbnail,
        )
        self.features = list(features or [])
        self.sketches = list(sketches or [])
        self.parameters = list(parameters or [])
        self.bodies = list(bodies or [])
        self.work_features = list(work_features or [])
        self.rollback_index: int | None = None   # End of Part; None = all features
        self.source_document = source_document
        self.camera = camera
        self.legacy = legacy or {}

    def _to_dict(self) -> dict:
        return {
            "features": list(self.features),
            "sketches": list(self.sketches),
            "parameters": list(self.parameters),
            "bodies": list(self.bodies),
            "workFeatures": list(self.work_features),
            "rollbackIndex": self.rollback_index,
            "sourceDocument": self.source_document,
            "camera": self.camera,
            "legacy": self.legacy,
        }

    def _from_dict(self, data: dict) -> None:
        self.features = list_field(data, "features")
        self.sketches = list_field(data, "sketches")
        self.parameters = list_field(data, "parameters")
        self.bodies = list_field(data, "bodies")
        self.work_features = list_field(data, "workFeatures")
        rb = data.get("rollbackIndex", data.get("rollback_index"))
        self.rollback_index = int(rb) if isinstance(rb, (int, float)) and not isinstance(rb, bool) else None
        self.source_document = dict_field(data, "sourceDocument") or None
        self.camera = dict_field(data, "camera") or None
        self.legacy = dict_field(data, "legacy")

    def reordered_features(self, from_index: int, to_index: int) -> list:
        """Return features reordered legally; raise on dependency violation.

        Pure: this method does not mutate the document (section 4.3).
        """
        from axion.core.part.features import validate_reorder
        return validate_reorder(self.features, from_index, to_index)

    def apply_reorder(self, from_index: int, to_index: int):
        """Reorder features in-place and keep the End-of-Part marker in place.

        ``rollbackIndex`` counts features, so moving a feature across the
        marker shifts it by one; moving within a side leaves it unchanged.
        """
        limit = self.rollback_index
        features = self.reordered_features(from_index, to_index)
        if limit is not None:
            if from_index < limit <= to_index:
                limit -= 1
            elif to_index < limit <= from_index:
                limit += 1
        self.features = features
        self.rollback_index = limit
        return self

    # -- Parameters table (section 4.4) ---------------------------------
    def parameters_view(self) -> list:
        """User + model parameter rows classified for the Parameters panel.

        Model rows come from driving sketch dimensions (``dN``); they are
        stored in the document's parameter table and are read-only by name.
        """
        model_names = set()
        for sketch in self.sketches:
            if not isinstance(sketch, Mapping):
                continue
            for dimension in sketch.get("dimensions", []):
                if isinstance(dimension, Mapping) and dimension.get("driving") is not False:
                    name = dimension.get("name")
                    if isinstance(name, str) and name:
                        model_names.add(name)
        view = []
        for row in self.parameters:
            if not isinstance(row, Mapping):
                continue
            item = dict(row)
            item["kind"] = "model" if item.get("name") in model_names else "user"
            view.append(item)
        for name in sorted(model_names):
            if not any(row.get("name") == name for row in view):
                view.append({"name": name, "expression": 0, "unit": "",
                             "comment": "Driving sketch dimension", "kind": "model"})
        return view

    def edit_parameter(self, name: str, expression, unit: str = "", comment: str = ""):
        """Set one parameter (created if absent) and invalidate dependents.

        Raises :class:`ValidationError` on a circular reference or bad formula;
        the document is unchanged on failure (section 4.4).
        """
        from axion.core.part.part_parameters import add_parameter, set_parameter
        rows = [dict(row) for row in self.parameters if isinstance(row, Mapping)]
        exists = any(row.get("name") == name for row in rows)
        if exists:
            rows = set_parameter(rows, name, expression)
            for row in rows:
                if row.get("name") == name:
                    if unit:
                        row["unit"] = unit
                    if comment:
                        row["comment"] = comment
        else:
            rows = add_parameter(rows, name, expression, unit, comment)
        self.parameters = rows
        self._mark_dependents(name)
        return self

    def rename_parameter(self, old: str, new: str):
        """Rename a parameter everywhere in the document (section 2.6)."""
        from axion.core.part.part_parameters import rename_parameter
        self.parameters = rename_parameter(self.parameters, old, new)
        self._replace_parameter_refs(old, new)
        self._mark_dependents(new)
        return self

    def remove_parameter(self, name: str):
        rows = [dict(row) for row in self.parameters
                if isinstance(row, Mapping) and row.get("name") != name]
        from axion.core.part.part_parameters import resolve_part_parameters
        resolve_part_parameters(rows)
        self.parameters = rows
        self._mark_dependents(name)
        return self

    def _replace_parameter_refs(self, old: str, new: str) -> None:
        import re
        pattern = re.compile(r"(?<![A-Za-z0-9_])" + re.escape(old) + r"(?![A-Za-z0-9_])")

        def replace(value):
            if isinstance(value, str):
                return pattern.sub(new, value)
            if isinstance(value, list):
                return [replace(item) for item in value]
            if isinstance(value, Mapping):
                return {key: replace(item) for key, item in value.items()}
            return value

        self.features = [replace(feature) for feature in self.features]
        self.sketches = [replace(sketch) for sketch in self.sketches]

    def _mark_dependents(self, name: str) -> None:
        """Flag sketches/features that reference a changed parameter."""
        needle = name
        for sketch in self.sketches:
            if isinstance(sketch, Mapping) and needle in str(sketch):
                sketch["status"] = "needs_rebuild"
        for feature in self.features:
            if isinstance(feature, Mapping) and needle in str(feature):
                feature["status"] = "needs_rebuild"

    def set_rollback(self, index: int | None):
        """Set End-of-Part rollback; model shows state up to that feature.

        ``None`` = all features. Validated against history (section 4.3);
        illegal rollback rejected. Rebuild applies it. Returns self.
        """
        from axion.core.part.features import validate_history
        validate_history(self.features, index)
        self.rollback_index = index
        return self

    def rebuild(self, tolerance: float = 0.1, use_cache: bool = True):
        """Rebuild all bodies from this document (Sprint 2, section 4.1).

        Single entry point returning a :class:`RebuildResult` with status per
        feature; ``features[] -> kernel -> B-rep/cached mesh``. If the optional
        OCCT kernel is missing, returns cached geometry + clear message instead
        of crashing. Local import avoids a cycle with ``rebuild.py``.
        """
        from axion.core.part.rebuild import rebuild
        return rebuild(self, tolerance=tolerance, use_cache=use_cache)

    def _validate(self) -> None:
        check_records(self.features, "features", ("id", "type"), MAX_FEATURES)
        check_records(self.sketches, "sketches", ("id",), MAX_SKETCHES)
        check_records(self.parameters, "parameters", ("name", "expression"), MAX_PARAMETERS)
        check_records(self.bodies, "bodies", ("id",), MAX_BODIES)
        check_records(self.work_features, "workFeatures", ("id", "type"), MAX_WORK_FEATURES)
        if self.source_document is not None and not isinstance(self.source_document, Mapping):
            raise ValidationError("data.sourceDocument must be an object.")
        if self.camera is not None and not isinstance(self.camera, Mapping):
            raise ValidationError("data.camera must be an object.")
