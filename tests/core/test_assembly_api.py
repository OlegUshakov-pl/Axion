"""Assembly solve API endpoint (Sprint 3, section 5.2)."""
from __future__ import annotations

from axion.server.api import Api

IDENTITY = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]


def test_assembly_solve_endpoint_returns_report():
    api = Api()
    payload = {"assembly": {
        "components": [
            {"id": "plate", "grounded": True, "transform": IDENTITY},
            {"id": "pin", "transform": [1, 0, 0, 30, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]},
        ],
        "constraints": [{"id": "seat", "type": "coincident",
                         "a": {"component": "plate", "point": [5, 0, 0]},
                         "b": {"component": "pin", "point": [0, 0, 0]}}],
    }}
    status, result = api.post("/api/assembly/solve", payload)
    assert status == 200
    assert result["status"] in ("ok", "under-constrained")
    assert abs(result["transforms"]["pin"][3] - 5.0) < 1e-3


def test_invalid_assembly_payload_is_reported():
    status, result = Api().post("/api/assembly/solve", {"assembly": {"components": [{"id": ""}]}})
    assert status in (400, 422)
    assert "error" in result
