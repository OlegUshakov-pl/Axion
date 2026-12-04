"""Compatibility shim: axion.core.kernel.native_curves ("native curve helpers").
New code must import from axion.core.kernel.
"""
from axion.core.kernel.native_curves import *  # noqa: F401,F403
from axion.core.kernel import native_curves as _impl  # noqa: F401
