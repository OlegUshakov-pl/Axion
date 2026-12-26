"""End-to-end: sketch -> extrude -> save -> reload through the Python core."""
from __future__ import annotations

import pytest

from axion.core import PartDocument, kernel, load, save
from axion.core.part import ExtrudeFeature, rebuild
from axion.core.sketch import Sketch

RECTANGLE_PROFILE = {
    "type": "polyline", "closed": True,
    "points": [[0, 0, 0], [10, 0, 0], [10, 10, 0], [0, 10, 0]],
}


def test_sketch_model_round_trip() -> None:
    sketch = Sketch.from_dict({
        "id": "s1", "name": "Sketch1", "plane": {"type": "xy"},
        "entities": [
            {"id": "e1", "type": "LINE", "points": [[0, 0], [10, 0]]},
            {"id": "e2", "type": "LINE", "points": [[10, 0], [10, 10]]},
            {"id": "e3", "type": "LINE", "points": [[10, 10], [0, 10]]},
            {"id": "e4", "type": "LINE", "points": [[0, 10], [0, 0]]},
        ],
    })
    assert sketch.validate() is None
    assert len(sketch.profile_entities) == 4
    assert Sketch.from_dict(sketch.to_dict()).to_dict() == sketch.to_dict()


@pytest.mark.skipif(not kernel.available(), reason="optional OCCT kernel not installed")
def test_sketch_extrude_save_reload(tmp_path) -> None:
    sketch = Sketch.from_dict({
        "id": "s1", "name": "Sketch1", "plane": {"type": "xy"},
        "entities": [
            {"id": "e1", "type": "LINE", "points": [[0, 0], [10, 0]]},
            {"id": "e2", "type": "LINE", "points": [[10, 0], [10, 10]]},
            {"id": "e3", "type": "LINE", "points": [[10, 10], [0, 10]]},
            {"id": "e4", "type": "LINE", "points": [[0, 10], [0, 0]]},
        ],
    })
    extrude = ExtrudeFeature(id="f1", profile=RECTANGLE_PROFILE, distance=5, vector=[0, 0, 5], operation="new")
    extrude.validate()

    # Rebuild geometry through the pure-Python core + optional kernel.
    result = rebuild({"version": 1, "features": [extrude.to_dict()],
                      "parameters": [], "sketches": [sketch.to_dict()]})
    assert result.kernel_available and not result.errors, result.errors
    assert result.features[0]["status"] == "built"
    assert len(result.bodies) == 1
    volume = result.bodies[0]["volume"]
    assert abs(volume - 100 * 5) < 1e-4, volume

    # Build a part document and persist it as a native .axprt ZIP.
    bodies = [{**body, "id": body.get("id") or body.get("bodyId") or f"body-{index}"}
              for index, body in enumerate(result.bodies)]
    part = PartDocument(
        name="Extruded",
        sketches=[sketch.to_dict()],
        features=[extrude.to_dict()],
        bodies=bodies,
        parameters=[],
    )
    part.validate()
    path = save(part, tmp_path / "extruded.axprt")
    assert path.is_file()

    restored = load(path)
    assert isinstance(restored, PartDocument)
    assert restored.features[0]["type"] == "extrude"
    assert restored.sketches[0]["id"] == "s1"
    assert restored.bodies[0]["id"] == bodies[0]["id"]
    assert abs(restored.bodies[0]["volume"] - volume) < 1e-6
