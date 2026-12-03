# Axion Architecture

## 1. Goal

Axion is split into a headless Python core, a local-only JSON server and a
thin web frontend. Geometry, feature rebuild, constraint solving and file
formats live in the core. JavaScript owns UI, viewport rendering, command
dispatch and display of data received from the core.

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
- One command dispatcher replaces the old `App.prototype.run` wrappers.
- `src/app.js` is a thin orchestrator over `document`, `viewport`, `browser`,
  `timeline`, `properties`, `ribbon` and `commands` modules.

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
browser client is `web/src/api-client.js`. Feature rebuild and constraint
solving still use the legacy Python workers and frontend code until their
dedicated migration phases; the core wrapper degrades gracefully when the
optional kernel is absent.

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
