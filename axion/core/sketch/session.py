"""Sketch session state machine (spec item #5).

A pure, UI-independent model of the Sketch → Finish Sketch lifecycle. It owns
no geometry; it tracks which mode is active, the active sketch id and the
active plane. The web frontend mirrors these exact transitions; keeping the
rules here makes the lifecycle testable independently of any UI.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from axion.core.errors import ValidationError

MODEL = "model"
SKETCH = "sketch"

VALID_PLANE_TYPES = ("xy", "xz", "yz", "workplane", "explicit", "face")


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

    @property
    def active(self) -> bool:
        return self.state == SKETCH

    @property
    def is_active(self) -> bool:
        return self.active

    def start(self, sketch_id: str, plane: dict[str, Any] | None = None) -> "SketchSession":
        """Enter sketch mode for ``sketch_id`` on ``plane``."""
        if not isinstance(sketch_id, str) or not sketch_id.strip():
            raise ValidationError("A sketch id is required to start a sketch session.")
        _check_plane(plane)
        self._history.append((self.state, self.sketch_id))
        self.state = SKETCH
        self.sketch_id = sketch_id
        self.plane = plane
        return self

    def edit(self, sketch_id: str, plane: dict[str, Any] | None = None) -> "SketchSession":
        """Re-enter an existing sketch; same transition rules as start."""
        return self.start(sketch_id, plane)

    def finish(self) -> "SketchSession":
        """Leave sketch mode; no-op safe when already in model mode."""
        self.state = MODEL
        self.sketch_id = None
        self.plane = None
        self._history.append((MODEL, None))
        return self

    def to_dict(self) -> dict[str, Any]:
        return {"state": self.state, "sketchId": self.sketch_id, "plane": self.plane, "active": self.active}


def _check_plane(plane: dict[str, Any] | None) -> None:
    if plane is None:
        return
    if not isinstance(plane, dict):
        raise ValidationError("A sketch plane must be an object.")
    plane_type = plane.get("type")
    if plane_type is not None and plane_type not in VALID_PLANE_TYPES:
        raise ValidationError(f"Unknown sketch plane type: {plane_type!r}.")
