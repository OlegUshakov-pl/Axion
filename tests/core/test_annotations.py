"""Manufacturing annotations: dimensions, tolerances, roughness, callouts."""
from __future__ import annotations

import pytest

from axion.core import ValidationError
from axion.core.drawing import (
    DimensionAnnotation,
    HatchAnnotation,
    LeaderAnnotation,
    MTextAnnotation,
    PositionCallout,
    RoughnessAnnotation,
    Tolerance,
    annotation_from_dict,
)


def test_tolerance_model() -> None:
    tol = Tolerance(fit_class="H7", numeric_deviations=True)
    tol.validate(); assert tol.to_dict()["class"] == "H7" and tol.to_dict()["numericDeviations"]
    with pytest.raises(ValidationError, match="lower tolerance must not exceed upper"):
        Tolerance(upper=0.1, lower=0.2).validate()


def test_dimension_annotation_with_tolerance() -> None:
    dim = DimensionAnnotation(id="d1", measurement=40.0, text="⌀40 H7",
                              tolerance=Tolerance(fit_class="H7", numeric_deviations=True), targets=["e1"])
    dim.validate(); data = dim.to_dict()
    assert data["type"] == "DIMENSION" and data["tolerance"]["class"] == "H7"
    assert isinstance(annotation_from_dict(data), DimensionAnnotation)


def test_roughness_annotation_gost_variants() -> None:
    rough = RoughnessAnnotation(id="r1", ra=1.6, variant="basic")
    rough.validate(); assert rough.to_dict()["ra"] == 1.6
    RoughnessAnnotation(id="r2", ra=3.2, variant="machining-allowance", machining_allowance=0.5).validate()
    with pytest.raises(ValidationError, match="Ra must be positive"):
        RoughnessAnnotation(id="x", ra=0).validate()
    with pytest.raises(ValidationError, match="Unsupported roughness variant"):
        RoughnessAnnotation(id="x", variant="weird").validate()


def test_position_callout() -> None:
    callout = PositionCallout(id="p1", number=3, target="e1", shape="circle", leader="arrow")
    callout.validate(); data = callout.to_dict()
    assert data["number"] == 3 and data["shape"] == "circle"
    assert isinstance(annotation_from_dict(data), PositionCallout)
    with pytest.raises(ValidationError, match="positive integer"):
        PositionCallout(id="x", number=0).validate()
    with pytest.raises(ValidationError, match="shape"):
        PositionCallout(id="x", shape="weird").validate()


def test_leader_mtext_hatch() -> None:
    LeaderAnnotation(id="l", points=[[0, 0], [10, 0], [10, 5]], text="note").validate()
    MTextAnnotation(id="m", text="hello", height=2.0, columns=2).validate()
    HatchAnnotation(id="h", spacing=2.0, pattern="ANSI31", boundary=[[0, 0], [1, 0], [1, 1]]).validate()
    with pytest.raises(ValidationError, match="at least two points"):
        LeaderAnnotation(id="l", points=[[0, 0]]).validate()
    with pytest.raises(ValidationError, match="positive"):
        MTextAnnotation(id="m", height=0).validate()
