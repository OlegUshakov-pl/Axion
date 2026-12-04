"""Compatibility shim: axion.core.kernel.geometry ("geometry kernel helpers").
New code must import from axion.core.kernel.
"""
from axion.core.kernel.geometry import *  # noqa: F401,F403
from axion.core.kernel import geometry as _impl  # noqa: F401
