"""Local JSON API backed by :mod:`axion.core`.

The API owns one active document. Every geometry computation delegates to the
core; this module only validates requests and formats responses.
"""
from __future__ import annotations

import base64
import binascii
import tempfile
import threading
from pathlib import Path

import axion
from axion.core import (
    AssemblyDocument,
    AxionError,
    DrawingDocument,
    FormatError,
    KernelError,
    KernelUnavailable,
    PartDocument,
    ValidationError,
    kernel,
    load,
    save,
)
from axion.core.document import Document
from axion.core.part.rebuild import rebuild as rebuild_part

ROOT = Path(__file__).resolve().parents[2]
DOCUMENT_TYPES = {
    "part": PartDocument,
    "assembly": AssemblyDocument,
    "drawing": DrawingDocument,
}


class ApiError(Exception):
    """A request the API can reject with a specific HTTP status."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class DocumentStore:
    """Thread-safe holder of the currently open Axion document."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.document: Document | None = None
        self.path: Path | None = None

    def _require(self) -> Document:
        if self.document is None:
            raise ApiError(409, "No document is open.")
        return self.document

    def new(self, args: dict) -> dict:
        kind = args.get("type")
        if kind not in DOCUMENT_TYPES:
            raise ApiError(422, f"Unknown document type: {kind!r}.")
        name = args.get("name", "Untitled")
        units = args.get("units", "mm")
        if not isinstance(name, str) or not name.strip():
            raise ApiError(422, "name must be a non-empty string.")
        try:
            document = DOCUMENT_TYPES[kind](name=name, units=units)
        except (ValidationError, AxionError) as error:
            raise ApiError(422, str(error)) from error
        with self._lock:
            self.document = document
            self.path = None
        return self.info()

    def open(self, args: dict) -> dict:
        source = args.get("path")
        temporary = None
        try:
            if source is not None:
                if not isinstance(source, str) or not source.strip():
                    raise ApiError(422, "path must be a non-empty string.")
                raw = Path(source).expanduser()
                if not raw.is_absolute():
                    raw = ROOT / raw
                path = raw.resolve()
                # Prevent path traversal outside the allowed root.
                if not path.is_relative_to(ROOT):
                    raise ApiError(422, "path must not escape the allowed root directory.")
            elif isinstance(args.get("data"), str):
                try:
                    raw = base64.b64decode(args["data"], validate=True)
                except (ValueError, binascii.Error):
                    raise ApiError(422, "data must be valid base64.") from None
                if not raw or len(raw) > 64 * 1024 * 1024:
                    raise ApiError(413, "Document data must be between 1 byte and 64 MiB.")
                suffix = ".kcad" if raw.lstrip()[:1] == b"{" else ".axprt"
                temporary = Path(tempfile.mkdtemp(prefix="axion-api-")) / ("document" + suffix)
                temporary.write_bytes(raw)
                path = temporary
            else:
                raise ApiError(422, "Provide either path or data.")
            document = load(path)
        except FileNotFoundError as error:
            raise ApiError(404, str(error)) from error
        except (FormatError, ValidationError, AxionError) as error:
            raise ApiError(422, str(error)) from error
        finally:
            if temporary is not None and temporary.exists():
                temporary.unlink()

        with self._lock:
            self.document = document
            self.path = None if source is None else Path(source)
        return self.info()

    def save(self, args: dict) -> dict:
        document = self._require()
        target = args.get("path")
        if target is None:
            target = self.path
        if target is None:
            raise ApiError(422, "Provide a path to save a new document.")
        if not isinstance(target, str) or not target.strip():
            raise ApiError(422, "path must be a non-empty string.")
        raw = Path(target).expanduser()
        if not raw.is_absolute():
            raw = ROOT / raw
        if not raw.resolve().is_relative_to(ROOT):
            raise ApiError(422, "path must not escape the allowed root directory.")
        path = raw.resolve()
        try:
            written = save(document, path)
        except (FormatError, ValidationError, AxionError) as error:
            raise ApiError(422, str(error)) from error
        with self._lock:
            self.path = written
        return {"path": str(written), "uuid": document.uuid, "bytes": written.stat().st_size}

    def close(self) -> dict:
        with self._lock:
            was_open = self.document is not None
            self.document = None
            self.path = None
        return {"closed": was_open}

    def info(self) -> dict:
        document = self._require()
        return {
            "uuid": document.uuid,
            "name": document.name,
            "type": document.document_type,
            "units": document.units,
            "schemaVersion": document.schema_version,
            "created": document.created,
            "modified": document.modified,
            "path": str(self.path) if self.path else None,
        }

    def validate(self) -> dict:
        document = self._require()
        try:
            document.validate()
        except ValidationError as error:
            raise ApiError(422, str(error)) from error
        return {"valid": True}

    def geometry(self) -> dict:
        return kernel.geometry(self._require())

    def rebuild(self, args: dict) -> dict:
        part = args.get("part")
        if part is None:
            document = self._require()
            if document.document_type != "part":
                raise ApiError(409, "The current document is not a part.")
            part = document
        tolerance = args.get("tolerance", 0.1)
        try:
            return rebuild_part(part, tolerance).to_dict()
        except ValidationError as error:
            raise ApiError(422, str(error)) from error

    def assembly_solve(self, args: dict) -> dict:
        """Solve an assembly constraint system from a request payload."""
        from axion.core.assembly import solve as solve_assembly
        assembly = args.get("assembly")
        if assembly is None:
            document = self._require()
            if document.document_type != "assembly":
                raise ApiError(409, "The current document is not an assembly.")
            assembly = document
        try:
            return solve_assembly(assembly).to_dict()
        except ValidationError as error:
            raise ApiError(422, str(error)) from error

    def project(self, args: dict) -> dict:
        direction = args.get("direction", "top")
        try:
            return kernel.project(self._require(), direction)
        except KernelError as error:
            raise ApiError(422, str(error)) from error

    def section(self, args: dict) -> dict:
        origin = args.get("origin", [0, 0, 0])
        normal = args.get("normal", [0, 0, 1])
        if not isinstance(origin, list) or not isinstance(normal, list):
            raise ApiError(422, "origin and normal must be arrays.")
        try:
            return kernel.section(self._require(), origin, normal)
        except KernelUnavailable as error:
            raise ApiError(503, str(error)) from error
        except KernelError as error:
            raise ApiError(422, str(error)) from error


class Api:
    """Route local HTTP requests to :class:`DocumentStore`."""

    def __init__(self, store: DocumentStore | None = None) -> None:
        self.store = store or DocumentStore()

    def health(self) -> dict:
        with self.store._lock:
            open_document = self.store.document is not None
        return {
            "status": "ok",
            "application": "Axion",
            "version": axion.__version__,
            "kernel": kernel.available(),
            "documentOpen": open_document,
        }

    def get(self, path: str) -> tuple[int, dict]:
        if path == "/api/health":
            return 200, self.health()
        if path == "/api/geometry":
            return 200, self.store.geometry()
        return 404, {"error": "Unknown API endpoint."}

    def post(self, path: str, payload: dict) -> tuple[int, dict]:
        store = self.store
        routes = {
            "/api/document/new": lambda: store.new(payload),
            "/api/document/open": lambda: store.open(payload),
            "/api/document/save": lambda: store.save(payload),
            "/api/rebuild": lambda: store.rebuild(payload),
            "/api/assembly/solve": lambda: store.assembly_solve(payload),
            "/api/view/project": lambda: store.project(payload),
            "/api/view/section": lambda: store.section(payload),
        }
        if path == "/api/command":
            command = payload.get("command")
            args = payload.get("args", {})
            if not isinstance(command, str) or not isinstance(args, dict):
                return 422, {"error": "command and args must be a string and an object."}
            commands = {
                "document.new": store.new,
                "document.open": store.open,
                "document.save": store.save,
                "document.close": lambda args: store.close(),
                "document.info": lambda args: store.info(),
                "document.validate": lambda args: store.validate(),
                "geometry": lambda args: store.geometry(),
                "part.rebuild": store.rebuild,
                "view.project": store.project,
                "view.section": store.section,
                "health": lambda args: self.health(),
            }
            command_handler = commands.get(command)
            if command_handler is None:
                return 404, {"error": f"Unknown command: {command!r}."}
            routes = {"__command__": lambda: command_handler(args)}
            path = "__command__"
        route_handler = routes.get(path)
        if route_handler is None:
            return 404, {"error": "Unknown API endpoint."}
        try:
            return 200, route_handler()
        except ApiError as error:
            return error.status, {"error": error.message}
        except (FormatError, ValidationError) as error:
            return 422, {"error": str(error)}
        except KernelUnavailable as error:
            return 503, {"error": str(error)}
        except KernelError as error:
            return 422, {"error": str(error)}
        except AxionError as error:
            return 422, {"error": str(error)}
        except Exception as error:
            return 500, {"error": ("Internal API error: " + str(error))[:500]}
