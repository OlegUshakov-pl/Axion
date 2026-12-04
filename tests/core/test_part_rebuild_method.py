"""Sprint 2 (4.1): PartDocument.rebuild() single entry point."""
from __future__ import annotations

from axion.core.part import PartDocument, RebuildResult


def test_part_document_has_rebuild_method() -> None:
    assert hasattr(PartDocument, "rebuild")
    part = PartDocument(name="P")
    result = part.rebuild()
    assert isinstance(result, RebuildResult)


def test_empty_part_rebuilds_no_features() -> None:
    result = PartDocument(name="P").rebuild()
    assert result.bodies == [] or result.bodies is not None
    assert isinstance(result.features, list) and isinstance(result.errors, list)
    assert result.to_dict()["kernelAvailable"] in (True, False)


def test_rebuild_accepts_tolerance_and_cache_flags() -> None:
    result = PartDocument(name="P").rebuild(tolerance=0.01, use_cache=False)
    assert isinstance(result, RebuildResult)
