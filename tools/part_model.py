"""Compatibility shim: axion.core.kernel.model ("history-based part rebuild").
New code must import from axion.core.kernel.
"""
from axion.core.kernel.model import *  # noqa: F401,F403
from axion.core.kernel import model as _impl  # noqa: F401
