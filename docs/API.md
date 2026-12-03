# Axion Local API

The local server exposes a JSON API on `127.0.0.1` only. It is the boundary
between the thin frontend and the headless Python core: all geometry and
document work happens in `axion.core`; HTTP handlers only validate requests.

Start it with `python3 tools/serve.py --open` (or `python3 -m axion.server.app`).
Both launchers expose the same API. `tools/serve.py` additionally keeps the
legacy DWG conversion and native worker endpoints needed by the current UI.

## Security rules

- The server binds to `127.0.0.1` only.
- `Host` must be `localhost:<port>` or `127.0.0.1:<port>`.
- Cross-origin `Origin` headers are rejected.
- POST requests require `X-Axion-Client: 1`. The legacy `X-Kestrel-Client`
  header is still accepted for transition.
- Request bodies are JSON objects limited to 64 MiB.
- Directory listings and hidden paths are not served.

## Endpoints

| Method | Path | Body | Result |
|--------|------|------|--------|
| `GET` | `/api/health` | — | Status, version, kernel availability |
| `GET` | `/api/geometry` | — | Cached meshes, faces and edges of the active document |
| `POST` | `/api/document/new` | `{"type":"part","name":"...","units":"mm"}` | Document info |
| `POST` | `/api/document/open` | `{"path":"..."}` or `{"data":"<base64>"}` | Document info |
| `POST` | `/api/document/save` | `{"path":"..."}` | Saved path and size |
| `POST` | `/api/command` | `{"command":"...","args":{}}` | Same result as the matching endpoint |
| `POST` | `/api/rebuild` | `{"part":{...},"tolerance":0.1}` | Rebuilt bodies and feature reports |
| `POST` | `/api/view/project` | `{"direction":"top"}` | Projected 2D polylines |
| `POST` | `/api/view/section` | `{"origin":[0,0,0],"normal":[0,0,1]}` | Native section curves |

`type` is `part`, `assembly` or `drawing`. Native extensions are `.axprt`,
`.axasm` and `.axdrw`; a legacy `.kcad` path is migrated on open.

### Command names

`document.new`, `document.open`, `document.save`, `document.close`,
`document.info`, `document.validate`, `geometry`, `part.rebuild`,
`view.project`, `view.section`, `health`.

### Example

```sh
curl -H 'X-Axion-Client: 1' -H 'Content-Type: application/json' \
  -d '{"type":"part","name":"Bracket"}' http://127.0.0.1:8000/api/document/new
```

```json
{"uuid":"...","name":"Bracket","type":"part","units":"mm",
 "schemaVersion":1,"created":"...","modified":"...","path":null}
```

Errors use a non-2xx status and `{"error":"..."}`. Kernel-dependent operations
return `503` with a clear message when the optional OCCT engine is not
installed; geometry read-back from cached meshes works without it.

The browser client is `web/src/api-client.js` (`Axion.Api`). It falls back to
standalone mode when `/api/health` is unreachable, so `Axion.html` keeps
working when opened directly from disk.
