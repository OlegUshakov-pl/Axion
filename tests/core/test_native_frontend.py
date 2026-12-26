"""Compatibility between the client-side native container and the Python core.

The standalone editor writes the same ZIP layout as ``axion.core.formats``.
These fixtures are produced by ``tests/native-format.test.js``; the core must
accept them without any frontend-specific conversion.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

from axion.core import load, save
from axion.core.formats.common import DOCUMENT_ENTRY, MANIFEST_ENTRY

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


def test_core_reads_frontend_part_fixture() -> None:
    path = FIXTURES / "frontend-part.axprt"
    document = load(path)
    assert document.document_type == "part"
    assert document.name == "JS bracket"
    assert document.uuid == "11111111-2222-4333-8444-555555555555"
    assert document.legacy["format"] == "kestrel-cad"
    assert len(document.features) == 1

    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read(MANIFEST_ENTRY))
        payload = json.loads(archive.read(DOCUMENT_ENTRY))
    assert manifest["application"] == "Axion"
    assert manifest["type"] == "part"
    assert payload["data"]["legacy"]["name"] == "JS bracket"


def test_core_reads_its_own_fixture_from_the_frontend(tmp_path) -> None:
    path = FIXTURES / "native-part.axprt"
    document = load(path)
    assert document.document_type == "part"
    assert document.name == "Core bracket"
    written = save(document, tmp_path / "roundtrip.axprt")
    reopened = load(written)
    assert reopened.name == document.name
    assert reopened.uuid == document.uuid
