"""Part rebuild pipeline: validation first, graceful kernel degradation."""
from __future__ import annotations

import pytest

from axion.core import ValidationError, kernel
from axion.core.errors import KernelError
from axion.core.part import PartDocument
from axion.core.part.rebuild import rebuild


def test_invalid_feature_history_raises_before_touching_kernel() -> None:
    with pytest.raises(ValidationError):
        rebuild({"version": 1, "features": [{"id": "x", "type": "nope"}], "parameters": [], "sketches": []})


def test_missing_kernel_returns_cached_geometry(monkeypatch) -> None:
    monkeypatch.setattr(kernel, "available", lambda: False)
    cached = [{"id": "cached", "vertices": [[0, 0, 0]], "faces": []}]
    result = rebuild(
        {"version": 1, "features": [{"id": "b1", "type": "box", "params": {}}],
         "parameters": [], "sketches": [], "bodies": cached},
    )
    assert result.kernel_available is False
    assert result.bodies == cached
    assert result.features[0]["status"] == "pending"
    assert result.errors


def test_kernel_error_is_reported_not_raised(monkeypatch) -> None:
    monkeypatch.setattr(kernel, "available", lambda: True)
    monkeypatch.setattr(kernel, "rebuild_part", lambda *a, **k: (_ for _ in ()).throw(KernelError("boom")))
    result = rebuild({"version": 1, "features": [], "parameters": [], "sketches": []})
    assert result.kernel_available is True
    assert result.errors == ["boom"]


def test_part_document_rebuild(monkeypatch) -> None:
    document = PartDocument(name="P", features=[{"id": "f1", "type": "extrude"}])
    captured = {}

    def fake_rebuild(part, tolerance=0.1):
        captured["part"] = part
        return {"bodies": [], "features": [{"id": "f1", "status": "built"}], "parameters": {}, "cachedFrom": 0}

    monkeypatch.setattr(kernel, "available", lambda: True)
    monkeypatch.setattr(kernel, "rebuild_part", fake_rebuild)
    result = rebuild(document)
    assert result.features[0]["status"] == "built"
    assert isinstance(captured["part"], PartDocument)


@pytest.mark.skipif(not kernel.available(), reason="optional OCCT kernel not installed")
def test_box_feature_rebuilds_real_geometry() -> None:
    result = rebuild({
        "version": 1,
        "features": [{"id": "b1", "type": "box",
                      "params": {"width": 10, "depth": 10, "height": 10}}],
        "parameters": [], "sketches": [],
    })
    assert result.kernel_available
    assert not result.errors
    assert len(result.bodies) == 1
    assert abs(result.bodies[0]["volume"] - 1000.0) < 1e-6
    assert result.features[0]["status"] == "built"
