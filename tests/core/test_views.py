"""Drawing views model and OCCT HLR / section."""
from __future__ import annotations

import base64
import io

import pytest

from axion.core import ValidationError, kernel
from axion.core.drawing import DrawingView, hlr_project, section_view


def test_drawing_view_round_trip_and_validation() -> None:
    view = DrawingView(id="v1", name="Top", type="orthographic", direction=[0, 0, 1], scale=2.0)
    view.validate(); data = view.to_dict()
    assert data["type"] == "orthographic" and data["scale"] == 2.0
    assert DrawingView.from_dict(data).id == "v1"
    with pytest.raises(ValidationError, match="Unsupported view type"):
        DrawingView(id="x", type="nope").validate()
    with pytest.raises(ValidationError, match="positive"):
        DrawingView(id="x", scale=0).validate()


def test_section_view_requires_section_plane() -> None:
    section = DrawingView(id="s", type="section", section_origin=[0, 0, 0], section_normal=[0, 0, 1])
    section.validate()
    with pytest.raises(ValidationError, match="section_origin"):
        DrawingView(id="s", type="section").validate()


@pytest.mark.skipif(not kernel.available(), reason="optional OCCT kernel not installed")
def test_real_hlr_and_section_on_native_brep() -> None:
    import cadquery as cq

    box = cq.Solid.makeBox(10, 10, 10)
    buffer = io.BytesIO(); box.exportBrep(buffer)
    solid = {"provider": "OCCT", "brep": base64.b64encode(buffer.getvalue()).decode(), "transform": None}

    result = hlr_project([solid], direction="iso")
    assert result["visibleEdgeCount"] >= 1
    assert result["visible"], result
    assert result["visibleEdgeCount"] >= result["hiddenEdgeCount"]

    section = section_view([solid], [0, 0, 5], [0, 0, 1])
    assert section["provider"] == "OCCT"
