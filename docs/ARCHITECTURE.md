# Axion Architecture

## 1. Goal

Axion is split into a headless Python core, a local-only JSON server and a
thin web frontend. Geometry, feature rebuild, constraint solving and file
formats live in the core (see `docs/MIGRATION.md`). JavaScript owns UI,
viewport rendering, command dispatch and display of data received from the core.

The single source of truth for the migration is `AXION_MIGRATION.md`.

## 2. Layout

```
axion/
├── core/               Pure Python, no UI and no server dependency
│   ├── part/           PartDocument, features, rebuild
│   ├── assembly/       AssemblyDocument, constraints
│   ├── drawing/        DrawingDocument, views, annotations
│   ├── sketch/         Entities, constraint solver
│   ├── geometry/       B-rep and display mesh abstractions
│   └── formats/        .axprt/.axasm/.axdrw, .kcad migration
└── server/             Local-only HTTP API (Phase 2)

web/
├── index.html          Frontend entry point
├── src/                Frontend modules (thin client)
└── styles/             Stylesheets

tests/                  Core (pytest) and web (Node/browser) tests
docs/                   Specifications and references
tools/                  Build, verification and native workers
examples/               Sample documents
```

## 3. Responsibilities

### `axion.core`

- Document model with `uuid`, `name`, `units`, `metadata`, `schema_version`,
  `to_dict()`, `from_dict()` and validation.
- Geometry, feature history, rebuild pipeline and the constraint solver.
- Native file formats and `.kcad` migration.
- Must be importable and testable with plain `pytest`, without a browser,
  without the server and without the optional CAD kernel.

### `axion.server`

- Local JSON API bound to `127.0.0.1` only.
- Host/Origin checks, local request header, path traversal protection and
  request size limits.
- Delegates every geometry computation to `axion.core`.

### `web`

- No geometry or kernel logic.
- `commands.js` is the single command dispatcher: `App.prototype.run` is one
  function and feature modules register handlers with `K.Commands.register`
  instead of monkey-patching; handlers delegate with `K.Commands.next`.
- `document-state.js` is the shared document state store feeding the Browser
  tree and Timeline; `document.js`, `browser.js`, `timeline.js`,
  `properties.js`, `ribbon.js`, `viewport.js`, `api-client.js` are the
  feature modules.
- `app.js` keeps application wiring; the base command handler is extracted to
  `commands-base.js`, feature handlers are registered modules, and
  Browser/Timeline read real document state. A full thin-orchestrator split
  continues in Phase 4.

## 4. Current state

The frontend is a classic-script application split into modules under
`web/src/`; `Axion.html` is the generated standalone bundle. The local-only
HTTP API lives in `axion.server`, and `web/src/api-client.js` is its thin
client. There is no `app.js` geometry kernel: all geometry, sketch solving,
feature rebuild, assembly solving, parameters and native formats live in
`axion.core`; the browser only dispatches commands and displays core results.

`axion.core` provides `Document`, `PartDocument`, `AssemblyDocument`,
`DrawingDocument`, `save`, `load`, `migrate_kcad`, the sketch solver and
profile validation, the part rebuild pipeline, the assembly solver, the BOM
and the optional kernel wrapper. OCCT workers were moved from `tools/` into
`axion.core.kernel`; `tools/*.py` now contains thin compatibility shims for
legacy command-line entry points only. The core degrades gracefully when the
optional kernel is absent (cached mesh + clear message).

`install.sh` (POSIX) and `install.bat` (Windows) provide one-command setup;
`python tools/verify.py` and `python -m pytest tests/core` are the full checks.
## 5. Development

Start the local application:

```sh
python3 tools/serve.py --open
```

Build the standalone HTML bundle:

```sh
python3 tools/build.py
```

Run the full verification suite:

```sh
python3 tools/verify.py
```

The application must remain runnable after every meaningful change.
