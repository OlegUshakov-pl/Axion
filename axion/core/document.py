"""Base document model shared by part, assembly and drawing documents.

The model is deliberately small and fully serializable. Every document carries
identity metadata and a type-specific ``data`` payload; unknown fields in a
loaded dictionary are ignored so newer writers stay forward compatible.
"""
from __future__ import annotations

import datetime as _dt
import uuid as _uuid
from collections.abc import Mapping
from copy import deepcopy

from axion.core.errors import ValidationError

SUPPORTED_SCHEMA_VERSION = 1

UNITS = frozenset({"mm", "cm", "m", "in", "ft", "unitless"})
MAX_NAME_LENGTH = 256
MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def utc_now() -> str:
    """Return a compact ISO 8601 UTC timestamp."""
    return _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def check_timestamp(value: object, field: str) -> str:
    if not isinstance(value, str) or not value:
        raise ValidationError(f"{field} must be a non-empty ISO 8601 string.")
    try:
        _dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ValidationError(f"{field} is not a valid ISO 8601 timestamp.") from error
    return value


def check_schema_version(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValidationError("schemaVersion must be an integer.")
    if value < 1:
        raise ValidationError("schemaVersion must be at least 1.")
    if value > SUPPORTED_SCHEMA_VERSION:
        from axion.core.errors import UnsupportedSchemaError

        raise UnsupportedSchemaError(
            f"Document schema version {value} is newer than the supported version "
            f"{SUPPORTED_SCHEMA_VERSION}; update Axion to open it."
        )
    return value


def check_uuid(value: object) -> str:
    if not isinstance(value, str):
        raise ValidationError("uuid must be a string.")
    try:
        _uuid.UUID(value)
    except ValueError as error:
        raise ValidationError("uuid must be an RFC 4122 UUID string.") from error
    return value


def copy_value(value: object) -> object:
    """Deep-copy a serializable value so documents never alias input data."""
    return deepcopy(value)


def list_field(data: Mapping, key: str) -> list:
    """Read an optional list field, rejecting wrong types explicitly."""
    value = data.get(key)
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValidationError(f"data.{key} must be a list.")
    return deepcopy(value)


def dict_field(data: Mapping, key: str) -> dict:
    """Read an optional mapping field, rejecting wrong types explicitly."""
    value = data.get(key)
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ValidationError(f"data.{key} must be an object.")
    return deepcopy(dict(value))


def check_records(records: object, field: str, required: tuple[str, ...],
                  max_count: int) -> list:
    """Validate a bounded list of JSON objects with required string fields."""
    if not isinstance(records, list):
        raise ValidationError(f"data.{field} must be a list.")
    if len(records) > max_count:
        raise ValidationError(f"data.{field} must not contain more than {max_count} entries.")
    for index, record in enumerate(records):
        if not isinstance(record, Mapping):
            raise ValidationError(f"data.{field}[{index}] must be an object.")
        for key in required:
            if not isinstance(record.get(key), str) or not record[key]:
                raise ValidationError(f"data.{field}[{index}].{key} must be a non-empty string.")
    return deepcopy(records)


class Document:
    """Base class for all Axion documents.

    Subclasses set :attr:`document_type` and :attr:`extension` and implement
    ``_to_dict`` and ``_from_dict`` for their payload.
    """

    document_type: str = ""
    extension: str = ""

    def __init__(
        self,
        name: str = "Untitled",
        units: str = "mm",
        metadata: Mapping | None = None,
        uuid: str | None = None,
        schema_version: int = SUPPORTED_SCHEMA_VERSION,
        created: str | None = None,
        modified: str | None = None,
        thumbnail: bytes | None = None,
    ) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValidationError("name must be a non-empty string.")
        if len(name) > MAX_NAME_LENGTH:
            raise ValidationError(f"name must not exceed {MAX_NAME_LENGTH} characters.")
        if units not in UNITS:
            raise ValidationError(f"Unsupported units {units!r}; expected one of {sorted(UNITS)}.")

        self.name = name
        self.units = units
        self.metadata: dict = {"title": "", "author": "", "description": "", "custom": {}}
        if metadata is not None:
            if not isinstance(metadata, Mapping):
                raise ValidationError("metadata must be an object.")
            for key in ("title", "author", "description"):
                value = metadata.get(key, "")
                if not isinstance(value, str):
                    raise ValidationError(f"metadata.{key} must be a string.")
                self.metadata[key] = value
            custom = metadata.get("custom", {})
            if not isinstance(custom, Mapping):
                raise ValidationError("metadata.custom must be an object.")
            self.metadata["custom"] = deepcopy(dict(custom))

        self.uuid = check_uuid(uuid) if uuid is not None else str(_uuid.uuid4())
        self.schema_version = check_schema_version(schema_version)
        self.created = check_timestamp(created, "created") if created is not None else utc_now()
        self.modified = check_timestamp(modified, "modified") if modified is not None else self.created
        self.thumbnail = self._check_thumbnail(thumbnail)

    @staticmethod
    def _check_thumbnail(value: bytes | None) -> bytes | None:
        if value is None:
            return None
        if not isinstance(value, (bytes, bytearray)):
            raise ValidationError("thumbnail must be bytes.")
        value = bytes(value)
        if not value.startswith(PNG_SIGNATURE):
            raise ValidationError("thumbnail must be a PNG image.")
        if not 0 < len(value) <= MAX_THUMBNAIL_BYTES:
            raise ValidationError("thumbnail must be between 1 byte and 2 MiB.")
        return value

    def touch(self) -> None:
        """Mark the document as modified now."""
        self.modified = utc_now()

    def to_dict(self) -> dict:
        """Return a deep, JSON-serializable snapshot of the document."""
        return {
            "uuid": self.uuid,
            "name": self.name,
            "units": self.units,
            "metadata": deepcopy(self.metadata),
            "schemaVersion": self.schema_version,
            "created": self.created,
            "modified": self.modified,
            "documentType": self.document_type,
            "data": self._to_dict(),
        }

    @classmethod
    def from_dict(cls, data: object, manifest: Mapping | None = None) -> "Document":
        """Build a document from a dictionary; unknown fields are ignored."""
        if not isinstance(data, Mapping):
            raise ValidationError("document.json must contain an object.")

        declared_type = data.get("documentType", cls.document_type)
        if declared_type != cls.document_type:
            raise ValidationError(
                f"Expected a {cls.document_type} document, got {declared_type!r}."
            )

        schema_version = data.get("schemaVersion")
        if schema_version is None and manifest is not None:
            schema_version = manifest.get("schemaVersion", SUPPORTED_SCHEMA_VERSION)
        schema_version = check_schema_version(schema_version)

        uuid = data.get("uuid")
        if uuid is None and manifest is not None:
            uuid = manifest.get("uuid")

        units = data.get("units")
        if units is None and manifest is not None:
            units = manifest.get("units", "mm")

        document = cls(
            name=data.get("name", "Untitled"),
            units=units if units is not None else "mm",
            metadata=data.get("metadata"),
            uuid=uuid,
            schema_version=schema_version,
            created=data.get("created"),
            modified=data.get("modified"),
        )
        document._from_dict(dict_field(data, "data"))
        document.validate()
        return document

    def validate(self) -> None:
        """Raise :class:`ValidationError` when the document is malformed."""
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValidationError("name must be a non-empty string.")
        check_timestamp(self.created, "created")
        check_timestamp(self.modified, "modified")
        check_uuid(self.uuid)
        check_schema_version(self.schema_version)
        self._check_thumbnail(self.thumbnail)
        self._validate()

    def _to_dict(self) -> dict:
        raise NotImplementedError

    def _from_dict(self, data: dict) -> None:
        raise NotImplementedError

    def _validate(self) -> None:
        """Subclass hook for payload validation."""

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.name!r} uuid={self.uuid}>"
