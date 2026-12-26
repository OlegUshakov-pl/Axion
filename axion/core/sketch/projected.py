"""ProjectedEntity (Sprint 1, section 2.1 + 3.5).

A projected reference inside a sketch: geometry projected from an edge / face /
axis / work plane (or another sketch entity). Core, serializable record; it
does NOT itself run the projection or rebinding. The Part layer already
re-projects projected geometry on rebuild and rebinds to a rebuilt body
(``tests/part-sketch``); this type carries the data + explicit
associative / broken status so it survives save/load (section 8) and fails
locally (``broken`` with a reason), not crashing the document.

- ``source_ref``: reference to the source (e.g. ``feature_id:edge_id`` /
  ``feature_id:face_id`` / work-axis id / work-plane id).
- ``associative``: if True, projection updates when source moves; if source is
  gone it becomes ``broken`` with a reason; if False it is a static snapshot.
- Construction projection is never profile (section 3.5); see ``profile.py``.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

from axion.core.errors import ValidationError

PROJECTED_KINDS = frozenset({"edge", "face", "axis", "work_plane", "point", "entity"})
STATUS_OK = "ok"
STATUS_BROKEN = "broken"

# reasons
REASON_FACE_NOT_FOUND = "face_not_found"
REASON_SOURCE_MISSING = "source_missing"
REASON_SOURCE_CHANGED = "source_changed"


@dataclass
class ProjectedEntity:
    """One projected reference in a sketch."""

    source_ref: str
    kind: str = "edge"
    associative: bool = True
    construction: bool = True              # projections are reference, not profile
    geometry: list = field(default_factory=list)   # projected sketch-local geometry
    status: str = STATUS_OK
    reason: str | None = None
    id: str | None = None

    def __post_init__(self) -> None:
        self.validate()

    def validate(self) -> None:
        if not isinstance(self.source_ref, str) or not self.source_ref:
            raise ValidationError("ProjectedEntity.source_ref must be a non-empty string.")
        if self.kind not in PROJECTED_KINDS:
            raise ValidationError(f"Unknown projected kind: {self.kind!r}.")
        if self.status not in (STATUS_OK, STATUS_BROKEN):
            raise ValidationError(f"Unknown projected status: {self.status!r}.")
        if not isinstance(self.associative, bool):
            raise ValidationError("ProjectedEntity.associative must be a boolean.")

    # --------------------------------------------------------------- status
    def mark_broken(self, reason: str) -> "ProjectedEntity":
        """Mark projection broken (e.g. source gone); does not raise."""
        self.status = STATUS_BROKEN
        self.reason = reason
        return self

    def mark_ok(self, geometry: list | None = None) -> "ProjectedEntity":
        self.status = STATUS_OK
        self.reason = None
        if geometry is not None:
            self.geometry = geometry
        return self

    @property
    def ok(self) -> bool:
        return self.status == STATUS_OK

    @property
    def is_profile(self) -> bool:
        return False  # projected reference is never profile

    # --------------------------------------------------------------- output
    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "source_ref": self.source_ref,
            "kind": self.kind,
            "associative": self.associative,
            "construction": self.construction,
            "geometry": list(self.geometry),
            "status": self.status,
            "reason": self.reason,
        }

    @classmethod
    def from_dict(cls, data: object) -> "ProjectedEntity":
        if not isinstance(data, Mapping):
            raise ValidationError("ProjectedEntity must be an object.")
        return cls(
            id=data.get("id"),
            source_ref=data.get("source_ref", data.get("sourceRef", "")),
            kind=data.get("kind", "edge"),
            associative=bool(data.get("associative", True)),
            construction=bool(data.get("construction", True)),
            geometry=list(data.get("geometry", [])),
            status=data.get("status", STATUS_OK),
            reason=data.get("reason"),
        )
