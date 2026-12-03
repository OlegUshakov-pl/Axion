"""Assembly documents: component instances and assembly constraints."""
from __future__ import annotations

from collections.abc import Mapping

from axion.core.document import Document, check_records, dict_field, list_field
from axion.core.errors import ValidationError

MAX_COMPONENTS = 1024
MAX_CONSTRAINTS = 1024
MAX_PARAMETERS = 256


class AssemblyDocument(Document):
    """A collection of placed components with assembly constraints."""

    document_type = "assembly"
    extension = ".axasm"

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
        components: list | None = None,
        constraints: list | None = None,
        parameters: list | None = None,
        entities: list | None = None,
        camera: dict | None = None,
        legacy: dict | None = None,
    ) -> None:
        super().__init__(
            name=name, units=units, metadata=metadata, uuid=uuid,
            schema_version=schema_version, created=created, modified=modified,
            thumbnail=thumbnail,
        )
        self.components = list(components or [])
        self.constraints = list(constraints or [])
        self.parameters = list(parameters or [])
        self.entities = list(entities or [])
        self.camera = camera
        self.legacy = legacy or {}

    def _to_dict(self) -> dict:
        return {
            "components": list(self.components),
            "constraints": list(self.constraints),
            "parameters": list(self.parameters),
            "entities": list(self.entities),
            "camera": self.camera,
            "legacy": self.legacy,
        }

    def _from_dict(self, data: dict) -> None:
        self.components = list_field(data, "components")
        self.constraints = list_field(data, "constraints")
        self.parameters = list_field(data, "parameters")
        self.entities = list_field(data, "entities")
        self.camera = dict_field(data, "camera") or None
        self.legacy = dict_field(data, "legacy")

    def _validate(self) -> None:
        check_records(self.components, "components", ("id",), MAX_COMPONENTS)
        check_records(self.constraints, "constraints", ("id", "type"), MAX_CONSTRAINTS)
        check_records(self.parameters, "parameters", ("name", "expression"), MAX_PARAMETERS)
        check_records(self.entities, "entities", ("id", "type"), 200_000)
        if self.camera is not None and not isinstance(self.camera, Mapping):
            raise ValidationError("data.camera must be an object.")
