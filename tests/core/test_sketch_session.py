"""Sketch → Finish Sketch session state machine."""
from __future__ import annotations

import pytest

from axion.core.errors import ValidationError
from axion.core.sketch import MODEL, SKETCH, SketchSession


def test_start_finish_edit_transitions() -> None:
    session = SketchSession()
    assert session.state == MODEL and not session.active
    session.start("s1", {"type": "xy"})
    assert session.state == SKETCH and session.active
    assert session.sketch_id == "s1"
    assert session.plane == {"type": "xy"}
    session.finish()
    assert session.state == MODEL and session.sketch_id is None and session.plane is None
    session.edit("s1", {"type": "face"})
    assert session.active and session.sketch_id == "s1"


def test_start_requires_sketch_id_and_valid_plane() -> None:
    session = SketchSession()
    with pytest.raises(ValidationError):
        session.start("", {"type": "xy"})
    with pytest.raises(ValidationError):
        session.start("s1", {"type": "cylinder"})
    with pytest.raises(ValidationError):
        session.start("s1", "not-a-dict")  # type: ignore[arg-type]
    assert not session.active


def test_finish_is_safe_when_inactive() -> None:
    session = SketchSession()
    session.finish()
    assert session.state == MODEL and session.sketch_id is None


def test_to_dict_shape() -> None:
    session = SketchSession().start("s1", {"type": "xy"})
    data = session.to_dict()
    assert data["active"] is True and data["sketchId"] == "s1" and data["state"] == SKETCH
