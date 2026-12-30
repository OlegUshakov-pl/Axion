"""Sprint 4 (P2): all kernel workers are importable from the installed package."""
from __future__ import annotations

import importlib

import axion.core.kernel as kernel


def test_kernel_workers_are_packaged_modules():
    for name in ("geometry", "sketch", "features", "model", "native_curves"):
        module = importlib.import_module(f"axion.core.kernel.{name}")
        assert module.__file__.endswith(f"{name}.py")


def test_core_has_no_sys_path_hack():
    from pathlib import Path

    import axion
    root = Path(axion.__file__).resolve().parent
    for source in root.rglob("*.py"):
        assert "sys.path.insert" not in source.read_text(encoding="utf-8"), source
