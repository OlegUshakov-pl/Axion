"""Compatibility shim: axion.core.kernel.features ("sweep / loft builders").
New code must import from axion.core.kernel.
"""
from axion.core.kernel.features import *  # noqa: F401,F403
from axion.core.kernel import features as _impl  # noqa: F401
