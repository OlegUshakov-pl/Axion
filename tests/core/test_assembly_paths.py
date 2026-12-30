"""Assembly component relative paths, link resolution and broken-link reports."""
from __future__ import annotations

import json
import zipfile

import pytest

from axion.core import AssemblyDocument, PartDocument, load, save
from axion.core.errors import ValidationError
from axion.core.formats.axasm import load_assembly, save_assembly_document


def test_relative_path_stored_and_resolved(tmp_path) -> None:
    parts = tmp_path / "asm" / "parts"
    parts.mkdir(parents=True, exist_ok=True)
    part = PartDocument(name="Bracket")
    save(part, parts / "bracket.axprt")

    assembly = AssemblyDocument(name="Asm")
    assembly.components = [
        {"id": "c1", "name": "Bracket", "path": str(parts / "bracket.axprt"), "transform": []}
    ]
    target = tmp_path / "asm" / "assembly.axasm"
    target.parent.mkdir(parents=True, exist_ok=True)
    save_assembly_document(assembly, target)

    stored = load_assembly(target)
    rel = stored.components[0]["path"]
    assert not rel.startswith("/") and rel == "parts/bracket.axprt"
    report = stored.resolve_paths(target.parent)
    assert report["c1"]["exists"] is True and report["c1"]["broken"] is False


def test_broken_link_reported(tmp_path) -> None:
    assembly = AssemblyDocument(name="Asm", components=[{"id": "c1", "path": "missing.axprt"}])
    target = tmp_path / "assembly.axasm"
    save(assembly, target)
    opened = load_assembly(target)
    report = opened.resolve_paths(target.parent)
    assert report["c1"]["broken"] is True and report["c1"]["exists"] is False


def test_absolute_paths_rejected() -> None:
    assembly = AssemblyDocument(name="Asm", components=[{"id": "c1", "path": "/etc/passwd"}])
    with pytest.raises(ValidationError):
        assembly.validate()


def test_duplicate_component_ids_rejected() -> None:
    assembly = AssemblyDocument(name="Asm", components=[{"id": "c1"}, {"id": "c1"}])
    with pytest.raises(ValidationError):
        assembly.validate()


def test_constraint_unknown_component_rejected() -> None:
    assembly = AssemblyDocument(
        name="Asm",
        components=[{"id": "c1"}],
        constraints=[{"id": "m1", "type": "coincident", "a": {"component": "nope"}, "b": {"component": "c1"}}],
    )
    with pytest.raises(ValidationError):
        assembly.validate()


def test_native_assembly_roundtrip_constraints(tmp_path) -> None:
    assembly = AssemblyDocument(
        name="Asm",
        components=[{"id": "c1", "path": "a.axprt"}, {"id": "c2", "path": "b.axprt"}],
        constraints=[{"id": "m1", "type": "plane-mate", "a": {"component": "c1"}, "b": {"component": "c2"}}],
    )
    target = tmp_path / "assembly.axasm"
    save(assembly, target)
    reopened = load(target)
    assert isinstance(reopened, AssemblyDocument)
    assert reopened.constraints[0]["type"] == "plane-mate"
    assert len(reopened.components) == 2
