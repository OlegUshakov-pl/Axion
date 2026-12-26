"""Clean local-only HTTP application for the Axion JSON API."""
from __future__ import annotations

import argparse
import json
import webbrowser
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from axion.server.api import Api
from axion.server.security import RequestError, decode_request_path, read_json, reject_reason, resolve_file

ROOT = Path(__file__).resolve().parents[2]


class AxionHandler(SimpleHTTPRequestHandler):
    """Static frontend plus the versioned local API."""

    server_version = "AxionLocal/2.0"
    api = Api()

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        super().end_headers()

    def local_request(self, post: bool = False) -> bool:
        reason = reject_reason(self.headers, self.server.server_port, post)
        if reason:
            self.json_response(403, {"error": reason})
            return False
        return True

    def json_response(self, status: int, data: dict) -> None:
        content = json.dumps(data).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def web_path(self) -> str:
        """Map the site root onto ``web/`` with stable static aliases."""
        path = decode_request_path(urlsplit(self.path).path)
        if path in ("/", "/index.html"):
            self.path = "/web/index.html"
        elif path.startswith(("/src/", "/styles/")):
            self.path = "/web" + path
        return urlsplit(self.path).path

    def do_GET(self):
        if not self.local_request():
            return
        path = self.web_path()
        if path.startswith("/api/"):
            status, response = self.api.get(path)
            self.json_response(status, response)
            return
        if path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        try:
            resolve_file(ROOT, urlsplit(self.path).path.lstrip("/"))
        except RequestError as error:
            self.send_error(error.status, error.message)
            return
        super().do_GET()

    def do_HEAD(self):
        if not self.local_request():
            return
        self.web_path()
        try:
            resolve_file(ROOT, urlsplit(self.path).path.lstrip("/"))
        except RequestError as error:
            self.send_error(error.status, error.message)
            return
        super().do_HEAD()

    def do_POST(self):
        if not self.local_request(post=True):
            return
        path = urlsplit(self.path).path
        try:
            payload = read_json(self.headers, self.rfile)
        except RequestError as error:
            self.json_response(error.status, {"error": error.message})
            return
        status, response = self.api.post(path, payload)
        self.json_response(status, response)

    def list_directory(self, path):
        self.send_error(403, "Directory listings are disabled")
        return None


def create_server(port: int = 8000) -> ThreadingHTTPServer:
    """Create a server bound to localhost only."""
    if port != 0 and not 1024 <= port <= 65535:
        raise ValueError("Port must be between 1024 and 65535 (or 0 for an ephemeral port).")
    server = ThreadingHTTPServer(("127.0.0.1", port), AxionHandler)
    server.daemon_threads = True
    return server


def main() -> None:
    parser = argparse.ArgumentParser(description="Axion local server and JSON API")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--open", action="store_true", help="Open the editor in a browser")
    args = parser.parse_args()
    server = create_server(args.port)
    url = f"http://localhost:{args.port}"
    print(f"Axion — {url}\nServing {ROOT}\nPress Ctrl+C to stop.", flush=True)
    if args.open:
        webbrowser.open(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
