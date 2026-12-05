import sys as _sys
from pathlib import Path as _Path
_AXION_ROOT = str(_Path(__file__).resolve().parents[1])
if _AXION_ROOT not in _sys.path:
    _sys.path.insert(0, _AXION_ROOT)
"""Compatibility shim: axion.core.kernel.sketch ("sketch profile extraction").
New code must import from axion.core.kernel.
"""
from axion.core.kernel.sketch import *  # noqa: F401,F403
from axion.core.kernel import sketch as _impl  # noqa: F401
