# KestrelCAD v2 — Command-by-Command Review

## Boundaries & Known Gaps

### Part Modeling (PART ribbon)

**Implemented in this release:**
- `PART NEW` — create a new part document
- `PART SKETCH` / `PART EDIT SKETCH` — dedicated sketch editor with rectangle, circle, line, point entities, named `dN` dimensions, constraints, planar solver
- `PART EXTRUDE` — turn closed profiles into features; extrude saved sketches directly
- `PART REVOLVE` — revolve a profile about an axis
- `PART SWEEP` — sweep a closed profile along a path sketch (new in v2)
- `PART LOFT` — loft through two or more ordered sketch profiles with `ruled`/`closed` options (new in v2)
- `PART HOLE` — simple, counterbore, countersink
- `PART FILLET` / `PART CHAMFER` — corner rounds and bevels
- `PART SHELL` — hollow out a solid with a wall thickness
- `PART PATTERN` — rectangular and circular patterns
- `PART MIRROR` — mirror about a plane
- `PART WORKPLANE` / `PART WORKAXIS` — construction features
- `PART REBUILD` — recompute the feature tree
- `PART PARAMETERS` — edit named expressions (reuse `PART PARAMETERS` + `K.Expressions`)
- `PART UNDO / PART REDO` — feature-list and drawing-history undo/redo
- `PART SELECT / SELECT BODY / SELECT FACE / SELECT EDGE / SELECT VERTEX` — filtering
- Timeline: drag reorder, suppress, delete, double-click editing, error badges, rollback marker

**Known gaps / not in scope:**
- Threads, sheet metal, CAM, FEA
- ARC entities in the sketch editor (rebuild engine supports them, UI does not yet)
- Direct editing / face move / face delete
- Assembly constraints (separate Assembly workspace)
- Threaded features, gear generation, spring coiling

### Native B-rep modeling (Solids ribbon, optional kernel)

**Requires:** local OpenCascade kernel via CadQuery (`requirements-kernel.txt`, Python 3.11+)

**Implemented:**
- Box, cylinder, cone, sphere, torus primitives
- Extrude (including inner wires), revolve, loft, sweep
- Boolean union / subtract / intersect
- Fillet, chamfer
- Shell, section, affine transforms
- `XEDGES`, `SECTIONCURVES`, `INTERFERE` / `CLEARANCE`
- STEP / IGES / BREP / STL export / `SOLIDINFO` / `SOLIDDETACH`

**Known gaps:**
- SAT / SAB file import (planar ACIS exchange separate)
- Mesh-to-BREP conversion beyond `SOLIDDETACH`
- Advanced surfacing (loft between non-planar sections, ruling grids)

### Drawing workspaces

- **Model** — PART ribbon + 3D features + feature timeline
- **Drawing** — drafting, dimensions, annotations, blocks, MTEXT/fields, search
- **Assembly** — constraints, rigid poses, component visibility

**Workspace switching:** Ctrl+K / command line works in every workspace. Undo history and drawing data are untouched across switches. `FINISH SKETCH` contextual tab preserved.

### File exchange

- `.kcad` version 3 persists editable objects and metadata (no format bump)
- Older `.kcad` v1/v2/v3 projects load without change
- DXF: supports AC1015/R2000 subset; unknown records preserved via `999` comments
- DWG requires separately installed LibreDWG codec bridge; not available on GitHub Pages
- Unsupported imports report rather than silently discard

### Parametric sketching

- Named expressions (`dN`, `Width`, `Height = Width * 0.6`)
- Planar nonlinear solver (one saved plane per drawing)
- Equations persist in `.kcad`; DXF carries evaluated geometry only

### Manufacturing drafting

- Tolerances, roughness symbols, position callouts, rotate-by-reference
- Repeat in right-click menu
- Associative hatch islands, leaders, tables

### Rich annotations: MTEXT, fields, search

- MTEXT with formatting, paragraphs, columns, bidirectional runs
- FIELDS bind to measurements, named parameters, aggregates, safe formulas
- FIND / REPLACE / Ctrl+F searches annotation content, protects linked fields

### Tests & build

```sh
python3 -m pip install -r requirements-dev.txt
python3 -m playwright install chromium
python3 tools/verify.py --previews
```

### License

MIT. Optional third-party tools (CadQuery/OpenCascade, GNU LibreDWG) keep their own licenses. ISO 286 tables ported from weiniuyun/fit-calculator. Parametric part naming ideas adapted from Artis-98/inventcraft (MIT, Copyright (c) 2026 SIA IITEG) — see THIRD-PARTY-NOTICES.md.
