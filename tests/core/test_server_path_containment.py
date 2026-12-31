"""Path-containment regression tests for the local API (see api.py).

Exercises DocumentStore.open / save against a real temp project root plus a
sibling directory that shares the root's name prefix — the classic
``str(path).startswith(root)`` bypass. Verifies out-of-root paths are rejected
at the containment check before any load/save happens.
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from axion.server import api


def _dummy_doc():
    return SimpleNamespace(
        uuid="00000000-0000-0000-0000-000000000000",
        name="Doc",
        document_type="part",
        units="mm",
        schema_version=1,
        created="2024-01-01T00:00:00+00:00",
        modified="2024-01-01T00:00:00+00:00",
        path=None,
    )


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "axion"
    root.mkdir()
    monkeypatch.setattr(api, "ROOT", root)
    (root / "doc.json").write_text(json.dumps({"ok": True}))
    return root


def _store(project):
    store = api.Api().store
    store.document = _dummy_doc()
    store.path = None
    return store


def test_in_relative_path_reaches_load(project, monkeypatch):
    load_calls: list = []

    def fake_load(p):
        load_calls.append(str(p))
        return _dummy_doc()

    monkeypatch.setattr(api, "load", fake_load)
    store = _store(project)
    store.open({"path": "doc.json"})
    assert load_calls, "a valid in-root path must reach load()"
    assert load_calls[0].endswith("doc.json")


def test_traversal_rejected_without_load(project, monkeypatch):
    load_calls: list = []

    def fake_load(p):  # pragma: no cover
        load_calls.append(p)
        return _dummy_doc()

    monkeypatch.setattr(api, "load", fake_load)
    store = _store(project)

    for evil in [
        "../axion-evil/secret.kcad",
        ".." + "/" + "axion-evil" + "/" + "secret.kcad",
        "nested/../../secret.kcad",
    ]:
        with pytest.raises(api.ApiError) as exc:
            store.open({"path": evil})
        assert exc.value.status == 422
        assert not load_calls, f"load() must not run for rejected path {evil!r}"


def test_sibling_prefix_traversal_rejected(project):
    # A sibling directory whose name starts with the root name must NOT open a
    # file inside it (this used to pass a str(path).startswith(root) check).
    (root := project).parent.mkdir(exist_ok=True)
    sibling = root.parent / "axion-evil" / "secret.kcad"
    sibling.parent.mkdir(parents=True, exist_ok=True)
    sibling.write_text("x")

    store = _store(project)
    with pytest.raises(api.ApiError) as exc:
        store.open({"path": str(sibling)})
    assert exc.value.status == 422


def test_save_traversal_rejected_without_write(project, monkeypatch):
    save_calls: list = []

    def fake_save(doc, p):  # pragma: no cover
        save_calls.append(p)
        return p

    monkeypatch.setattr(api, "save", fake_save)
    store = _store(project)

    with pytest.raises(api.ApiError) as exc:
        store.save({"path": "../axion-evil/secret2.kcad"})
    assert exc.value.status == 422
    assert not save_calls, "save() must not be called for an out-of-root path"
