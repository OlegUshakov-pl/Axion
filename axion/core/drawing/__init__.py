"""Drawing documents: sheets, projected views and annotations."""
from __future__ import annotations

from axion.core.drawing.annotations import (
    ANNOTATION_TYPES,
    Annotation,
    DimensionAnnotation,
    HatchAnnotation,
    LeaderAnnotation,
    MTextAnnotation,
    PositionCallout,
    RoughnessAnnotation,
    Tolerance,
    annotation_from_dict,
)
from axion.core.drawing.bom import (
    BOM,
    Balloon,
    BOMEntry,
    auto_number,
    bom_csv,
    bom_to_balloons,
    build_assembly_bom,
    build_bom,
    sync_drawing_bom,
)
from axion.core.drawing.document import DrawingDocument
from axion.core.drawing.views import (
    DIRECTIONS,
    VIEW_TYPES,
    DrawingView,
    hlr_project,
    section_view,
)

__all__ = [
    "ANNOTATION_TYPES", "Annotation", "Balloon", "BOM", "BOMEntry", "DIRECTIONS",
    "DimensionAnnotation", "DrawingDocument", "DrawingView", "HatchAnnotation",
    "LeaderAnnotation", "MTextAnnotation", "PositionCallout", "RoughnessAnnotation",
    "Tolerance", "VIEW_TYPES", "annotation_from_dict", "auto_number", "bom_to_balloons",
    "build_bom", "hlr_project", "section_view",
    "bom_csv", "build_assembly_bom", "sync_drawing_bom",
]
