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

## 4. Current state (Phase 0)

Phase 0 established the directory layout and branding. Phase 1 added the
headless document model and the native ZIP formats. The frontend is still the
existing classic-script application; its modules live in `web/src/` and the
generated standalone bundle is `Axion.html`. The server API is added in Phase 2
and the frontend split in Phase 3.

`axion.core` provides `Document`, `PartDocument`, `AssemblyDocument`,
`DrawingDocument`, `save`, `load`, `migrate_kcad` and the optional kernel
wrapper with headless geometry, projection and rebuild helpers. `axion.server`
provides the local-only JSON API (`security`, `api`, `app`) and the thin
browser client is `web/src/api-client.js`. Part feature history is validated in pure Python and rebuilt through
`axion.core.part.rebuild`; the planar constraint solver is a pure-Python port
(`axion.core.sketch.solver`). Actual OCCT geometry is still produced by the
optional kernel wrapped from `tools/` (transitional `TODO: remove after
migration`); the frontend keeps its own solver until it is wired to the core.
The core degrades gracefully when the optional kernel is absent.

Phase 5 removed temporary compatibility shims; `docs/MIGRATION.md` lists the
remaining intentional on-disk legacy support. `install.sh` (POSIX) and
`install.bat` (Windows) provide one-command developer setup, and
`python3 tools/verify.py` is the full check.

Phase 3 added a single command dispatcher, extracted `commands`, `document`,
`document-state`, `browser`, `timeline`, `properties`, `ribbon`, `viewport`
and `api-client` modules, removed dead code from the audit, and connected the
Browser tree and Timeline to shared real document state.

Until Phase 5, compatibility aliases are marked with
`TODO: remove after migration`.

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
