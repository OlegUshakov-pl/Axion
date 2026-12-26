"""Shared request validation for the local-only Axion server."""
from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import unquote

MAX_BYTES = 64 * 1024 * 1024
LOCAL_HEADER = "X-Axion-Client"


class RequestError(Exception):
    """A request rejected by the local security boundary."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


def reject_reason(headers, port: int, post: bool = False) -> str | None:
    """Return an error message when a request is not allowed locally."""
    host = headers.get("Host", "")
    allowed = {f"localhost:{port}", f"127.0.0.1:{port}"}
    if host not in allowed:
        return "Only a localhost Host header is allowed."
    origin = headers.get("Origin")
    if origin and origin != "http://" + host:
        return "Cross-origin requests are not allowed."
    if post:
        if headers.get(LOCAL_HEADER) != "1":
            return "Missing local application request header."
    return None


def read_json(headers, stream) -> dict:
    """Read a bounded JSON object from a POST request."""
    if headers.get("Transfer-Encoding"):
        raise RequestError(400, "A length-delimited JSON request is required.")
    content_type = headers.get("Content-Type", "").split(";")[0]
    if content_type != "application/json":
        raise RequestError(400, "A length-delimited JSON request is required.")
    try:
        length = int(headers.get("Content-Length", "-1"))
    except ValueError:
        length = -1
    if not 1 <= length <= MAX_BYTES:
        raise RequestError(413, "Request size must be between 1 byte and 64 MiB.")
    raw = stream.read(length)
    if len(raw) != length:
        raise RequestError(422, "Incomplete request body.")
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise RequestError(422, "Malformed JSON request.") from None
    if not isinstance(payload, dict):
        raise RequestError(422, "Expected a structured request object.")
    return payload


def decode_request_path(path: str) -> str:
    """Percent-decode a request path up to three times (bounded).

    Checking only the raw path lets a client smuggle ``.git`` through
    ``/%2egit/config`` or ``/%2Egit%2fconfig`` (audit P1).
    """
    decoded = path
    for _ in range(3):
        next_value = unquote(decoded)
        if next_value == decoded:
            break
        decoded = next_value
    return decoded


def resolve_file(root: Path, relative: str) -> Path:
    """Resolve a path inside ``root``; reject traversal and hidden entries."""
    root = root.resolve()
    candidate = (root / decode_request_path(relative)).resolve()
    if not candidate.is_relative_to(root):
        raise RequestError(403, "Path outside application root.")
    if any(part.startswith(".") for part in candidate.relative_to(root).parts):
        raise RequestError(403, "Hidden paths are not served.")
    return candidate
