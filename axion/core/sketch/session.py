"""Sketch session state machine (spec item #5).

A pure, UI-independent model of the Sketch -> Finish Sketch lifecycle. The web
frontend mirrors these exact transitions; keeping the rules here makes the
lifecycle testable independently of any UI.

Lifecycle API (Sprint 1, section 3.1):
``start / add_entity / add_constraint / add_dimension / solve / finish / edit /
cancel``.

Geometry ownership is *additive*: a session may optionally own an in-memory
sketch draft (entities, constraints, dimensions, parameters). Sessions created
and used purely as a lifecycle state machine (the previous behaviour, still
used by the frontend mirror) work unchanged; the ``add_*`` / ``solve`` methods
require an active session with an owned draft.

Undo is per-sketch-session (not global): ``cancel`` restores the snapshot taken
at ``start``; ``undo`` / ``redo`` walk a per-session stack. Per-document undo
across Finish is a frontend/core document concern, not global session chaos.
"""
from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from axion.core.errors import ValidationError
from axion.core.sketch.dimensions import (
    SketchDimension,
    dimension_constraints,
    dimension_parameters,
)
from axion.core.sketch.entities import SketchEntity
from axion.core.sketch.solver import solve as _solve
from axion.core.sketch.solver import validate_constraints

MODEL = "model"
SKETCH = "sketch"

VALID_PLANE_TYPES = (
    "xy", "xz", "yz", "workplane", "explicit", "face",
    "origin_xy", "origin_yz", "origin_xz", "work_plane", "planar_face",
)


@dataclass
class SketchSession:
    """Track sketch vs model mode and the active sketch."""

    state: str = MODEL
    sketch_id: str | None = None
    plane: dict[str, Any] | None = None
    _history: list[tuple[str, str | None]] = field(default_factory=list)

    def __init__(self, state: str = MODEL, sketch_id: str | None = None,
                 plane: dict[str, Any] | None = None) -> None:
        self.state = state
        self.sketch_id = sketch_id
        self.plane = plane
        self._history = []
        # Optional owned sketch draft (additive; unused by pure lifecycle use).
        self.sketch: dict[str, Any] | None = None
        self._sketch_snapshot: dict[str, Any] | None = None
        self._undo: list[dict[str, Any]] = []
        self._redo: list[dict[str, Any]] = []

    # --------------------------------------------------------------- mode
    @property
    def active(self) -> bool:
        return self.state == SKETCH

    @property
    def is_active(self) -> bool:
        return self.active

    def start(self, sketch_id: str, plane: dict[str, Any] | None = None,
              sketch: Mapping | None = None) -> SketchSession:
        """Enter sketch mode for ``sketch_id`` on ``plane``.

        If ``sketch`` is given, the session owns a draft copy; otherwise an
        empty draft is created. A snapshot is taken for ``cancel``.
        """
        if not isinstance(sketch_id, str) or not sketch_id.strip():
            raise ValidationError("A sketch id is required to start a sketch session.")
        _check_plane(plane)
        self._history.append((self.state, self.sketch_id))
        self.state = SKETCH
        self.sketch_id = sketch_id
        self.plane = plane
        self.sketch = _new_draft(sketch_id, plane, sketch)
        self._sketch_snapshot = copy.deepcopy(self.sketch)
        self._undo = []
        self._redo = []
        return self

    def edit(self, sketch_id: str, plane: dict[str, Any] | None = None,
             sketch: Mapping | None = None) -> SketchSession:
        """Re-enter an existing sketch; same transition rules as start."""
        return self.start(sketch_id, plane, sketch)

    def finish(self) -> SketchSession:
        """Leave sketch mode; no-op safe when already in model mode."""
        self.state = MODEL
        self.sketch_id = None
        self.plane = None
        self.sketch = None
        self._history.append((MODEL, None))
        return self

    def cancel(self) -> SketchSession:
        """Abort the active sketch: restore snapshot + prior mode, no changes."""
        self._undo = []
        self._redo = []
        if self._history:
            prev_state, prev_id = self._history.pop()
            self.state = prev_state
            self.sketch_id = prev_id
        else:
            self.state = MODEL
            self.sketch_id = None
        self.plane = None
        # Cancel discards session edits; caller's original mapping was copied.
        self.sketch = copy.deepcopy(self._sketch_snapshot) if self._sketch_snapshot is not None else None
        return self

    # ------------------------------------------------------- draft editing
    def add_entity(self, entity: Mapping) -> SketchSession:
        """Validate + append a sketch entity to the owned draft."""
        draft = self._require_draft()
        if not isinstance(entity, Mapping):
            raise ValidationError("Sketch entity must be an object.")
        raw = dict(entity)
        # Validate via the core entity model; normalize id/type, keep extra keys.
        checked = SketchEntity.from_dict(raw)  # raises ValidationError
        self._push_undo()
        draft["entities"].append({**raw, "id": checked.id, "type": checked.type})
        return self

    def add_constraint(self, constraint: Mapping) -> SketchSession:
        """Validate + append a constraint referencing existing entities."""
        draft = self._require_draft()
        if not isinstance(constraint, Mapping):
            raise ValidationError("Constraint must be an object.")
        entity_ids = {e.get("id") for e in draft["entities"] if isinstance(e, Mapping)}
        validate_constraints([dict(constraint)], entity_ids=entity_ids)
        cid = constraint.get("id")
        if any(isinstance(c, Mapping) and c.get("id") == cid for c in draft["constraints"]):
            raise ValidationError(f"Duplicate constraint id: {cid!r}.")
        self._push_undo()
        draft["constraints"].append(dict(constraint))
        return self

    def add_dimension(self, dimension: SketchDimension | Mapping) -> SketchDimension:
        """Add a driving/reference :class:`SketchDimension`; assigns ``dN``."""
        draft = self._require_draft()
        dim = _coerce_dimension(dimension)
        # Entity references must resolve against current draft entities.
        entity_ids = {e.get("id") for e in draft["entities"] if isinstance(e, Mapping)}
        for ref in dim.refs:
            if ref.get("entity") not in entity_ids:
                raise ValidationError(f"Dimension references missing entity {ref.get('entity')!r}.")
        taken = {d.name for d in draft["dimensions"] if isinstance(d, SketchDimension) and d.name}
        if not dim.name:
            dim.assign_name(taken)
        elif dim.name in taken:
            raise ValidationError(f"Duplicate dimension name: {dim.name!r}.")
        self._push_undo()
        draft["dimensions"].append(dim)
        return dim

    def set_construction(self, entity_id: str, construction: bool) -> SketchSession:
        """Toggle ``construction`` on an entity.

        Construction geometry is never part of a profile (section 3.5 /
        ``profile_entities`` / ``validate_profile``), but it can still be
        referenced by constraints. Deleting profile entities removes dependent
        constraints per the solver; construction flagging does not.
        """
        draft = self._require_draft()
        if not isinstance(construction, bool):
            raise ValidationError("construction must be a boolean.")
        for entity in draft["entities"]:
            if isinstance(entity, Mapping) and entity.get("id") == entity_id:
                self._push_undo()
                entity["construction"] = construction
                return self
        raise ValidationError(f"Unknown entity: {entity_id!r}.")

    def solve(self, apply: bool = True, **kwargs: Any):
        """Solve the owned draft (constraints + driving dimensions + parameters)."""
        draft = self._require_draft()
        dims = [d for d in draft["dimensions"] if isinstance(d, SketchDimension)]
        constraints = list(draft["constraints"]) + dimension_constraints(list(dims))
        # merge user params + model dN params, dedupe by name (model dims win)
        merged: dict[str, Any] = {}
        for row in draft.get("parameters", []):
            if isinstance(row, Mapping) and isinstance(row.get("name"), str):
                merged[row["name"]] = row
        for row in dimension_parameters(list(dims)):
            merged[row["name"]] = row
        doc = {**draft, "parameters": list(merged.values())}
        # Shallow-copy shares the entities list so ``apply`` commits back in place.
        return _solve(doc, constraints, apply=apply, **kwargs)

    # ---------------------------------------------------------------- undo
    def undo(self) -> SketchSession:
        """Undo last draft edit within this sketch session."""
        draft = self._require_draft()
        if not self._undo:
            return self
        self._redo.append(copy.deepcopy(draft))
        self.sketch = self._undo.pop()
        return self

    def redo(self) -> SketchSession:
        """Redo within this sketch session."""
        draft = self._require_draft()
        if not self._redo:
            return self
        self._undo.append(copy.deepcopy(draft))
        self.sketch = self._redo.pop()
        return self

    # --------------------------------------------------------------- output
    def to_dict(self) -> dict[str, Any]:
        return {"state": self.state, "sketchId": self.sketch_id, "plane": self.plane, "active": self.active}

    # -------------------------------------------------------------- helpers
    def _require_draft(self) -> dict[str, Any]:
        if not self.active or self.sketch is None:
            raise ValidationError("No active sketch session with an owned draft.")
        return self.sketch

    def _push_undo(self) -> None:
        if self.sketch is not None:
            self._undo.append(copy.deepcopy(self.sketch))
            self._redo = []


def _new_draft(sketch_id: str, plane: dict[str, Any] | None, sketch: Mapping | None) -> dict[str, Any]:
    base = dict(sketch) if isinstance(sketch, Mapping) else {}
    return {
        "id": sketch_id,
        "name": base.get("name", "Sketch"),
        "plane": base.get("plane", plane or {"type": "xy"}),
        "entities": [dict(e) for e in base.get("entities", []) if isinstance(e, Mapping)],
        "constraints": [dict(c) for c in base.get("constraints", []) if isinstance(c, Mapping)],
        "dimensions": list(base.get("dimensions", [])),
        "parameters": list(base.get("parameters", [])),
    }


def _coerce_dimension(dimension: SketchDimension | Mapping) -> SketchDimension:
    if isinstance(dimension, SketchDimension):
        return dimension
    if isinstance(dimension, Mapping):
        return SketchDimension(**dimension)  # type: ignore[arg-type]
    raise ValidationError("Dimension must be a SketchDimension or object.")


def _check_plane(plane: dict[str, Any] | None) -> None:
    if plane is None:
        return
    if not isinstance(plane, dict):
        raise ValidationError("A sketch plane must be an object.")
    plane_type = plane.get("type")
    if plane_type is not None and plane_type not in VALID_PLANE_TYPES:
        raise ValidationError(f"Unknown sketch plane type: {plane_type!r}.")
