# Axion Migration Specification

**Project:** KestrelCAD → Axion  
**Date:** 2026-12-03  
**Goal:** Simplify the codebase for long-term maintainability by extracting a pure Python core, introducing clean document formats, renaming the project to Axion, and turning the current JavaScript frontend into a thin client. Target UX is close to Fusion 360 while preserving the strong 2D drafting and manufacturing annotation capabilities.

**Language policy:** English only — all code, comments, commit messages, UI strings, documentation, and variable names must be in English.

---

## 1. High-Level Goals

1. **Maintainability first** — dramatically reduce complexity of the current monolithic `app.js` (5275 lines) and tangled responsibilities.
2. **Python core** — all geometry, feature history, constraint solving, document model, and file formats live in a pure, independently testable Python package.
3. **Thin web frontend** — JavaScript only handles UI, viewport rendering, command dispatch, and display of data received from the core.
4. **Clean native formats**:
   - `.axprt` — Part
   - `.axasm` — Assembly
   - `.axdrw` — Drawing
5. **Fusion-like UX** — Browser tree, Timeline (feature history), Properties panel, contextual ribbon, ViewCube.
6. **Preserve strengths** — Keep the existing high-quality 2D drafting tools, MTEXT, fields, tolerances, roughness symbols, balloons, etc.
7. **Backward compatibility** — Old `.kcad` files (v1–v4) must still open and be migratable.
8. Offline single-HTML file is **not** a hard requirement anymore.

---

## 2. Target Architecture

```
axion/
├── core/                          # Pure Python package (no UI)
│   ├── __init__.py
│   ├── document.py                # Base document + shared metadata
│   ├── part/
│   │   ├── __init__.py
│   │   ├── document.py            # PartDocument
│   │   ├── features.py
│   │   └── rebuild.py
│   ├── assembly/
│   │   ├── __init__.py
│   │   ├── document.py
│   │   └── constraints.py
│   ├── drawing/
│   │   ├── __init__.py
│   │   ├── document.py
│   │   ├── views.py
│   │   └── annotations.py
│   ├── sketch/
│   │   ├── __init__.py
│   │   ├── solver.py
│   │   └── entities.py
│   ├── geometry/
│   │   ├── __init__.py
│   │   ├── brep.py
│   │   └── mesh.py
│   ├── formats/
│   │   ├── __init__.py
│   │   ├── axprt.py
│   │   ├── axasm.py
│   │   ├── axdrw.py
│   │   ├── kcad.py                # Migration from old .kcad
│   │   └── common.py
│   └── kernel.py                  # OCCT / CadQuery wrapper
├── server/                        # Local HTTP API (evolved from tools/serve.py)
│   ├── __init__.py
│   ├── app.py
│   ├── api.py
│   └── security.py
├── web/                           # Frontend (moved from current src/)
│   ├── index.html
│   ├── src/
│   │   ├── app.js                 # Becomes thin orchestrator
│   │   ├── commands.js            # Single dispatcher
│   │   ├── document.js
│   │   ├── viewport.js
│   │   ├── browser.js
│   │   ├── timeline.js
│   │   ├── properties.js
│   │   ├── ribbon.js
│   │   └── ...
│   └── styles/
├── tests/
│   ├── core/                      # pytest
│   └── web/                       # Existing JS + browser tests (migrated)
├── docs/
│   ├── FORMATS.md
│   ├── ARCHITECTURE.md
│   ├── API.md
│   └── MIGRATION.md
├── tools/
├── examples/
├── README.md
└── pyproject.toml                 # or setup.cfg / requirements
```

**Key principle:**  
The `core` package must be usable completely without the web frontend or server (headless). All tests for geometry, features, and formats run with plain `pytest`.

---

## 3. Naming & Branding Rules

| Old                         | New                  |
|----------------------------|----------------------|
| KestrelCAD / Kestrel CAD   | Axion                |
| Kestrel                    | Axion                |
| kestrel                    | axion                |
| Kestrel-CAD.html           | Axion.html           |
| `Kestrel` global namespace  | `Axion`              |
| localStorage keys          | `axion.*`            |
| CSS classes / IDs          | replace `kestrel` → `axion` |

- Update all user-visible strings, window titles, about dialogs, log messages.
- Keep temporary compatibility aliases only where absolutely necessary during transition, and mark them clearly with `# TODO: remove after migration`.

---

## 4. Native File Formats

### 4.1 Common Structure

Every Axion document is a **ZIP archive** containing:

```
manifest.json
document.json
thumbnail.png          # optional, 256×256 or 512×512
```

### 4.2 manifest.json (required)

```json
{
  "format": "axion",
  "type": "part" | "assembly" | "drawing",
  "schemaVersion": 1,
  "uuid": "550e8400-e29b-41d4-a716-446655440000",
  "units": "mm",
  "created": "2026-12-03T10:00:00Z",
  "modified": "2026-12-03T12:30:00Z",
  "application": "Axion",
  "applicationVersion": "0.1.0"
}
```

### 4.3 document.json

- Contains the full serializable state of the document.
- Must be versioned via `schemaVersion` in the manifest.
- Unknown fields are ignored on load (forward compatibility).
- Newer schema versions than the reader supports → hard error with clear message.

### 4.4 File Extensions

| Extension | Document type | Notes |
|-----------|---------------|-------|
| `.axprt`  | Part          | Feature history, sketches, parameters, solid bodies |
| `.axasm`  | Assembly      | Component instances + assembly constraints |
| `.axdrw`  | Drawing       | Sheets, projected/section views, annotations |

### 4.5 Backward Compatibility

- All existing `.kcad` files (versions 1–4) must open.
- On open: detect old format → run `migrate_kcad()` → produce in-memory Axion document.
- On first save of a migrated document: offer (or automatically use) the new extension.
- Keep ability to export back to `.kcad` during transition if useful.

Detailed format specification must be written in `docs/FORMATS.md`.

---

## 5. Core Package Requirements

### 5.1 Public API (minimum)

```python
from axion.core import (
    PartDocument,
    AssemblyDocument,
    DrawingDocument,
    load,
    save,
    migrate_kcad,
)

# Create
part = PartDocument(name="Bracket", units="mm")
asm  = AssemblyDocument(name="Assembly1")
drw  = DrawingDocument(name="Drawing1")

# Persist
save(part, "bracket.axprt")
doc = load("bracket.axprt")
```

### 5.2 Document Base

Every document must support:

- `uuid`
- `name`
- `units`
- `metadata` (title, author, description, custom properties…)
- `schema_version`
- Clean `to_dict()` / `from_dict()` serialization
- Validation method

### 5.3 PartDocument (priority)

- Feature list (extrude, revolve, hole, fillet, chamfer, pattern, mirror, workplanes…)
- Sketches with constraints
- Parameters (model + user)
- Rebuild pipeline using the kernel
- Cached display mesh + exact B-rep when kernel is available

### 5.4 Kernel

- Wrapper around existing CadQuery / OCP code.
- Must degrade gracefully when kernel is not installed (return cached mesh, mark as read-only where needed).
- Clear error messages.

---

## 6. Server API (Local only)

Evolve current `tools/serve.py` into a clean JSON API.

**Minimum endpoints:**

```
POST   /api/document/new          { "type": "part" | "assembly" | "drawing", "name": "..." }
POST   /api/document/open         (multipart or path)
POST   /api/document/save
POST   /api/command               { "command": "...", "args": { ... } }
POST   /api/rebuild
GET    /api/geometry              (mesh, edges, etc. for current document)
POST   /api/view/project
POST   /api/view/section
GET    /api/health
```

- Bind only to `127.0.0.1`.
- Keep existing security measures (Host/Origin checks, path traversal protection, size limits, etc.).
- All geometry computation happens in the Python core.

---

## 7. Frontend Rules (web/)

1. **No geometry or kernel logic** in JavaScript.
2. Single command dispatcher instead of 13+ `App.prototype.run` wrappers.
3. `app.js` becomes a thin orchestrator.
4. Clear separation of modules (document, viewport, browser, timeline, properties, ribbon, commands…).
5. All user-facing strings in English.
6. Gradually replace direct document mutation with API calls to the Python core.

---

## 8. Phased Execution Plan

### Phase 0 — Foundation & Rename (do first)

- [x] Rename Kestrel → Axion everywhere (code, UI, comments, localStorage, build artifacts, docs).
- [x] Create the new directory structure shown above.
- [x] Move current frontend code into `web/`.
- [x] Create empty `core/` package with correct `__init__.py`.
- [x] Write initial `docs/FORMATS.md` and `docs/ARCHITECTURE.md`.
- [x] Ensure the application still starts and basic 2D drafting works.

### Phase 1 — Core Skeleton + Formats

- [x] Implement `PartDocument`, `AssemblyDocument`, `DrawingDocument` skeletons.
- [x] Implement `save` / `load` for `.axprt`, `.axasm`, `.axdrw`.
- [x] Implement `migrate_kcad()` (at least structural migration).
- [x] Add `pytest` tests: create → save → load → verify round-trip.
- [x] Basic validation and schemaVersion handling.

### Phase 2 — Server API

- [x] Clean local API on top of the core.
- [x] Frontend can create / open / save documents through the API.
- [x] Simple rebuild path works (e.g. extrude).

### Phase 3 — Frontend Simplification

- [x] Single command dispatcher.
- [x] Split monolithic `app.js`.
- [x] Remove dead code identified in the audit.
- [x] Connect Browser tree and Timeline to real document state from core.

### Phase 4 — Feature Migration (order)

1. Part feature history + rebuild
2. Sketch + constraint solver
3. Core modeling features (Extrude, Revolve, Hole, Fillet, Chamfer…)
4. Work features (planes, axes)
5. Assembly constraints
6. Drawing views (replace current stubs with real HLR / section via OCCT)
7. BOM + balloons
8. Remaining annotations and manufacturing tools

### Phase 5 — Cleanup & Polish

- [ ] Remove all temporary compatibility shims.
- [ ] Full test suite green.
- [ ] Documentation complete.
- [ ] One-command developer setup.

---

## 9. Rules for AI Agents (mandatory)

```
- Use English only.
- Keep the application runnable after every meaningful change.
- Prefer small, focused commits with clear messages.
- Never break loading of existing .kcad files until migration is solid and tested.
- Core must remain pure Python and independently testable with pytest.
- Do not put geometry, feature rebuild, or constraint solving logic in the frontend.
- Follow the directory structure defined in this document.
- Write tests for every new core module.
- When in doubt, prefer clarity and explicitness over cleverness.
- Mark all temporary compatibility code with clear TODOs.
```

---

## 10. Success Criteria (Definition of Done for the migration)

- Project is named Axion everywhere.
- Clean separation: `core` (Python) + `server` + `web`.
- Native formats `.axprt` / `.axasm` / `.axdrw` work with round-trip tests.
- Old `.kcad` files open and can be saved in new formats.
- Monolithic `app.js` is broken up; single command dispatcher exists.
- Basic Part modeling (sketch → extrude → save → reload) works through the Python core.
- Codebase is significantly easier to understand and extend.
- All critical paths covered by automated tests.

---

## 11. Reference Documents (to be created/updated)

- `docs/FORMATS.md` — full file format specification
- `docs/ARCHITECTURE.md` — system architecture and responsibilities
- `docs/API.md` — server API reference
- `docs/MIGRATION.md` — how .kcad is migrated
- `README.md` — updated for Axion

---

**End of Specification**

This document is the single source of truth for the migration.  
All implementation work should follow it.
```
