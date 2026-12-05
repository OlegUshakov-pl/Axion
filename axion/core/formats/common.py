"""Shared ZIP container logic for the native Axion document formats."""
from __future__ import annotations

import json
import zipfile
from collections.abc import Mapping
from pathlib import Path

import axion
from axion.core.document import (
    SUPPORTED_SCHEMA_VERSION,
    Document,
    check_timestamp,
    check_uuid,
)
from axion.core.errors import FormatError, UnsupportedSchemaError, ValidationError

FORMAT = "axion"
APPLICATION = "Axion"
APPLICATION_VERSION = axion.__version__
MANIFEST_ENTRY = "manifest.json"
DOCUMENT_ENTRY = "document.json"
THUMBNAIL_ENTRY = "thumbnail.png"
MAX_FILE_BYTES = 64 * 1024 * 1024
MAX_UNCOMPRESSED_BYTES = 64 * 1024 * 1024
MAX_ZIP_ENTRIES = 32
MAX_THUMBNAIL_BYTES = 8 * 1024 * 1024

TYPE_TO_EXTENSION = {
    "part": ".axprt",
    "assembly": ".axasm",
    "drawing": ".axdrw",
}
EXTENSION_TO_TYPE = {extension: kind for kind, extension in TYPE_TO_EXTENSION.items()}


def _json_text(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def manifest_for(document: Document) -> dict:
    """Build a manifest consistent with ``document.to_dict()``."""
    return {
        "format": FORMAT,
        "type": document.document_type,
        "schemaVersion": document.schema_version,
        "uuid": document.uuid,
        "units": document.units,
        "created": document.created,
        "modified": document.modified,
        "application": APPLICATION,
        "applicationVersion": APPLICATION_VERSION,
    }


def validate_manifest(manifest: object) -> dict:
    """Validate the required manifest fields of a native document."""
    if not isinstance(manifest, Mapping):
        raise FormatError("manifest.json must contain an object.")
    if manifest.get("format") != FORMAT:
        raise FormatError("This is not an Axion document (missing axion format).")
    document_type = manifest.get("type")
    if document_type not in TYPE_TO_EXTENSION:
        raise FormatError(f"Unknown document type in manifest: {document_type!r}.")
    version = manifest.get("schemaVersion")
    if isinstance(version, bool) or not isinstance(version, int) or version < 1:
        raise FormatError("manifest.schemaVersion must be an integer of at least 1.")
    if version > SUPPORTED_SCHEMA_VERSION:
        raise UnsupportedSchemaError(
            f"Document schema version {version} is newer than the supported version "
            f"{SUPPORTED_SCHEMA_VERSION}; update Axion to open it."
        )
    try:
        check_uuid(manifest.get("uuid"))
        check_timestamp(manifest.get("created"), "manifest.created")
        check_timestamp(manifest.get("modified"), "manifest.modified")
    except ValidationError as error:
        raise FormatError(f"Invalid manifest: {error}") from error
    if not isinstance(manifest.get("units"), str):
        raise FormatError("manifest.units must be a string.")
    return dict(manifest)


def _document_class(document_type: str) -> type[Document]:
    # Local imports avoid a cycle with axion.core.__init__.
    from axion.core.assembly import AssemblyDocument
    from axion.core.drawing import DrawingDocument
    from axion.core.part import PartDocument

    return {
        "part": PartDocument,
        "assembly": AssemblyDocument,
        "drawing": DrawingDocument,
    }[document_type]


def _resolve_output_path(document: Document, path: str | Path) -> Path:
    output = Path(path).expanduser()
    suffix = output.suffix.lower()
    if not suffix:
        return output.with_suffix(document.extension)
    if suffix not in EXTENSION_TO_TYPE:
        raise FormatError(
            f"Unsupported extension {suffix!r}; expected one of {sorted(TYPE_TO_EXTENSION.values())}."
        )
    if EXTENSION_TO_TYPE[suffix] != document.document_type:
        raise FormatError(
            f"Extension {suffix!r} does not match a {document.document_type} document "
            f"(expected {document.extension})."
        )
    return output


def save(document: Document, path: str | Path) -> Path:
    """Write a native Axion ZIP document and return the path used."""
    if not isinstance(document, Document):
        raise FormatError("save() expects an Axion Document instance.")
    document.validate()
    output = _resolve_output_path(document, path)
    document.touch()

    payload = document.to_dict()
    manifest = manifest_for(document)
    if payload["uuid"] != manifest["uuid"] or payload["schemaVersion"] != manifest["schemaVersion"]:
        raise FormatError("Document and manifest identity fields disagree.")

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(MANIFEST_ENTRY, _json_text(manifest))
        archive.writestr(DOCUMENT_ENTRY, _json_text(payload))
        if document.thumbnail is not None:
            archive.writestr(THUMBNAIL_ENTRY, document.thumbnail)
    return output


def _reject_constant(value: str):
    raise ValueError(f"Non-finite JSON constant {value!r} is not allowed.")


def _read_json(archive: zipfile.ZipFile, entry: str) -> object:
    try:
        with archive.open(entry) as stream:
            raw = stream.read(MAX_UNCOMPRESSED_BYTES + 1)
        if len(raw) > MAX_UNCOMPRESSED_BYTES:
            raise FormatError(f"{entry} exceeds the uncompressed size limit.")
        return json.loads(raw.decode("utf-8"), parse_constant=_reject_constant)
    except KeyError as error:
        raise FormatError(f"Missing {entry} in Axion document.") from error
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError) as error:
        raise FormatError(f"Invalid JSON in {entry}: {error}") from error


def _check_match(manifest: dict, payload: Mapping) -> None:
    for field in ("uuid", "units", "schemaVersion"):
        if field in payload and payload[field] != manifest[field]:
            raise FormatError(f"manifest.{field} does not match document.json.")
    if payload.get("documentType") != manifest["type"]:
        raise FormatError("manifest.type does not match document.json.documentType.")


def load(path: str | Path) -> Document:
    """Open a native Axion document, or structurally migrate a legacy ``.kcad``."""
    source = Path(path).expanduser()
    if not source.is_file():
        raise FileNotFoundError(f"Document not found: {source}")
    if source.stat().st_size > MAX_FILE_BYTES:
        raise FormatError("Document exceeds the 64 MiB size limit.")

    if source.suffix.lower() == ".kcad":
        from axion.core.formats.kcad import migrate_kcad

        return migrate_kcad(source)

    try:
        with zipfile.ZipFile(source) as archive:
            entries = archive.infolist()
            if len(entries) > MAX_ZIP_ENTRIES:
                raise FormatError(f"Axion document contains too many entries (limit {MAX_ZIP_ENTRIES}).")
            total = sum(max(0, entry.file_size) for entry in entries)
            if total > MAX_UNCOMPRESSED_BYTES:
                raise FormatError("Axion document exceeds the uncompressed size limit.")
            for entry in entries:
                if entry.file_size > MAX_UNCOMPRESSED_BYTES:
                    raise FormatError(f"{entry.filename} exceeds the uncompressed size limit.")
            manifest = validate_manifest(_read_json(archive, MANIFEST_ENTRY))
            payload = _read_json(archive, DOCUMENT_ENTRY)
            if not isinstance(payload, Mapping):
                raise FormatError("document.json must contain an object.")
            _check_match(manifest, payload)
            document = _document_class(manifest["type"]).from_dict(payload, manifest)
            if THUMBNAIL_ENTRY in archive.namelist():
                with archive.open(THUMBNAIL_ENTRY) as stream:
                    thumbnail = stream.read(MAX_THUMBNAIL_BYTES + 1)
                if len(thumbnail) > MAX_THUMBNAIL_BYTES:
                    raise FormatError("Thumbnail exceeds the size limit.")
                document.thumbnail = thumbnail
            document.validate()
            return document
    except zipfile.BadZipFile as error:
        raise FormatError("The file is not a valid Axion ZIP document.") from error
    except UnicodeDecodeError as error:
        raise FormatError("Axion document contains invalid UTF-8 text.") from error


def save_part(document: Document, path: str | Path) -> Path:
    """Save a part document to ``.axprt``."""
    if document.document_type != "part":
        raise FormatError("save_part() expects a PartDocument.")
    return save(document, path)


def save_assembly(document: Document, path: str | Path) -> Path:
    """Save an assembly document to ``.axasm``."""
    if document.document_type != "assembly":
        raise FormatError("save_assembly() expects an AssemblyDocument.")
    return save(document, path)


def save_drawing(document: Document, path: str | Path) -> Path:
    """Save a drawing document to ``.axdrw``."""
    if document.document_type != "drawing":
        raise FormatError("save_drawing() expects a DrawingDocument.")
    return save(document, path)
