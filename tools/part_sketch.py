"""Compatibility shim: axion.core.kernel.sketch ("sketch profile extraction").
New code must import from axion.core.kernel.
"""
from axion.core.kernel.sketch import *  # noqa: F401,F403
from axion.core.kernel import sketch as _impl  # noqa: F401
