"""Part rebuild pipeline.

Feature history is validated in pure Python; geometry is produced by the
optional OCCT kernel through :func:`axion.core.kernel.rebuild_part`. When the
kernel is unavailable the result reports ``kernel_available=False`` and any
cached bodies are returned unchanged instead of failing.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import axion.core.kernel as kernel
from axion.core.errors import KernelError, KernelUnavailable
from axion.core.part.document import PartDocument
from axion.core.part.features import validate_history


@dataclass
class RebuildResult:
    bodies: list = field(default_factory=list)
    features: list = field(default_factory=list)
    sketches: list = field(default_factory=list)
    work_features: list = field(default_factory=list)
    parameters: dict = field(default_factory=dict)
    rollback_index: int | None = None
    kernel_available: bool = True
    cached_from: int = 0
    errors: list = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "bodies": self.bodies,
            "features": self.features,
            "sketches": self.sketches,
            "workFeatures": self.work_features,
            "parameters": self.parameters,
            "rollbackIndex": self.rollback_index,
            "kernelAvailable": self.kernel_available,
            "cachedFrom": self.cached_from,
            "errors": self.errors,
        }


def rebuild(part: object, tolerance: float = 0.1, use_cache: bool = True) -> RebuildResult:
    """Rebuild all bodies from a part document or a part dict."""
    if isinstance(part, PartDocument):
        payload = part.to_dict()["data"]
        source = part
    else:
        payload = dict(part) if hasattr(part, "keys") else {}
        source = None

    features = validate_history(
        payload.get("features", []),
        payload.get("rollbackIndex") if "rollbackIndex" in payload else payload.get("rollback_index"),
    )
    rollback = payload.get("rollbackIndex", payload.get("rollback_index"))
    request = {
        "version": 1,
        "features": features,
        "sketches": payload.get("sketches", []),
        "parameters": payload.get("parameters", []),
        "workFeatures": payload.get("workFeatures", payload.get("work_features", [])),
    }
    if rollback is not None:
        request["rollbackIndex"] = rollback

    cached_bodies = list(payload.get("bodies", []))

    if not kernel.available():
        return RebuildResult(
            bodies=cached_bodies,
            features=[
                {"id": feature["id"], "type": feature["type"],
                 "name": feature.get("name") or feature["id"], "status": "pending"}
                for feature in features
            ],
            work_features=list(request["workFeatures"]),
            rollback_index=rollback,
            kernel_available=False,
            errors=["Optional OpenCascade engine is not installed; showing cached geometry."],
        )

    try:
        if source is not None:
            output = kernel.rebuild_part(source, tolerance)
        else:
            output = kernel.rebuild_part(request, tolerance)
    except KernelUnavailable:
        return RebuildResult(
            bodies=cached_bodies, rollback_index=rollback, kernel_available=False,
            errors=["Optional OpenCascade engine is not installed; showing cached geometry."],
        )
    except KernelError as error:
        return RebuildResult(
            bodies=cached_bodies, rollback_index=rollback, kernel_available=True,
            errors=[str(error)],
        )

    return RebuildResult(
        bodies=output.get("bodies", []),
        features=output.get("features", []),
        sketches=output.get("sketches", []),
        work_features=list(request["workFeatures"]),
        parameters=output.get("parameters", {}),
        rollback_index=output.get("rollbackIndex") if output.get("rollbackIndex") is not None else rollback,
        cached_from=output.get("cachedFrom", 0),
    )


def validate_history_or_raise(features: object, rollback_index: int | None = None) -> list:
    """Public pure-Python history validation entry point."""
    return validate_history(features, rollback_index)
