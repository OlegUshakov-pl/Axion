"""Drawing documents: sheets, views, entities and annotations."""
from __future__ import annotations

from collections.abc import Mapping

from axion.core.document import Document, check_records, dict_field, list_field
from axion.core.errors import ValidationError

MAX_ENTITIES = 200_000
MAX_LAYERS = 512
MAX_SHEETS = 64
MAX_VIEWS = 256
MAX_ANNOTATIONS = 4096


class DrawingDocument(Document):
    """A 2D drawing with production metadata and manufacturing annotations."""

    document_type = "drawing"
    extension = ".axdrw"

    def __init__(
        self,
        name: str = "Untitled",
        units: str = "mm",
        metadata: Mapping | None = None,
        uuid: str | None = None,
        schema_version: int = 1,
        created: str | None = None,
        modified: str | None = None,
        thumbnail: bytes | None = None,
        sheets: list | None = None,
        views: list | None = None,
        entities: list | None = None,
        layers: list | None = None,
        annotations: list | None = None,
        production: dict | None = None,
        bom: dict | None = None,
        balloons: list | None = None,
        camera: dict | None = None,
        source_document: dict | None = None,
        legacy: dict | None = None,
    ) -> None:
        super().__init__(
            name=name, units=units, metadata=metadata, uuid=uuid,
            schema_version=schema_version, created=created, modified=modified,
            thumbnail=thumbnail,
        )
        self.sheets = list(sheets or [])
        self.views = list(views or [])
        self.entities = list(entities or [])
        self.layers = list(layers or [])
        self.annotations = list(annotations or [])
        self.production = production if production is not None else {}
        self.bom = dict(bom) if isinstance(bom, Mapping) else None
        self.balloons = list(balloons or [])
        self.camera = camera
        self.source_document = source_document
        self.legacy = legacy or {}

    def _to_dict(self) -> dict:
        return {
            "sheets": list(self.sheets),
            "views": list(self.views),
            "entities": list(self.entities),
            "layers": list(self.layers),
            "annotations": list(self.annotations),
            "production": self.production,
            "bom": self.bom,
            "balloons": list(self.balloons),
            "camera": self.camera,
            "sourceDocument": self.source_document,
            "legacy": self.legacy,
        }

    def _from_dict(self, data: dict) -> None:
        self.sheets = list_field(data, "sheets")
        self.views = list_field(data, "views")
        self.entities = list_field(data, "entities")
        self.layers = list_field(data, "layers")
        self.annotations = list_field(data, "annotations")
        self.production = dict_field(data, "production")
        self.bom = dict_field(data, "bom") or None
        self.balloons = list_field(data, "balloons")
        self.camera = dict_field(data, "camera") or None
        self.source_document = dict_field(data, "sourceDocument") or None
        self.legacy = dict_field(data, "legacy")

    def _validate(self) -> None:
        check_records(self.sheets, "sheets", ("id",), MAX_SHEETS)
        check_records(self.views, "views", ("id",), MAX_VIEWS)
        check_records(self.entities, "entities", ("id", "type"), MAX_ENTITIES)
        check_records(self.layers, "layers", ("id",), MAX_LAYERS)
        check_records(self.annotations, "annotations", ("id", "type"), MAX_ANNOTATIONS)
        if not isinstance(self.production, Mapping):
            raise ValidationError("data.production must be an object.")
        for field in ("camera", "sourceDocument"):
            value = self.camera if field == "camera" else self.source_document
            if value is not None and not isinstance(value, Mapping):
                raise ValidationError(f"data.{field} must be an object.")
