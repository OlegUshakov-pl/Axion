# TASK-2 Phase 0: Drawing-Assembly Analysis

*Analysis only — no code changes. Based on the pre-migration KestrelCAD
codebase, now named Axion. `src/` paths are now under `web/src/`.*

## 1. How a native solid is stored today

**Format:** `.kcad` version 3 (backward-compatible with v1/v2).

**PartDocument** (`src/part-document.js`):
- `features` array: each feature has `id`, `type` ∈ `['box','extrude','cut','revolve','fillet','chamfer','shell','sketch','workplane','workaxis','hole','pattern','mirror','sweep','loft']`, `name`, `params` (object), `suppressed` (bool), `rollbackIndex`.
- `parameters` array: `[{name, expression}]` — named expressions reused via `K.Expressions`.
- `sketches` array: `[{id, name, plane, entities, constraints, projected}]`.
- `rollbackIndex` — marks the last good feature before failures; rebuild resumes from there.

**Native B-rep body** (stored per-entity in the drawing database):
- `type: 'MESH'` or `e.solid` present.
- When `e.solid` is present: `e.solid.provider === 'OCCT'`, `e.solid.brep` (string, Base64-encoded), `e.solid.transform` (16-float array), `e.solid.version`, `e.solid.volume`, `e.solid.area`, `e.solid.edgePolylines`, `e.solid.edges`, `e.solid.faces`, `e.solid.triangleFaces`, `e.solid.meshHash` (integrity guard).
- `validate(e)` in `src/kernel.js` checks: solid present, brep string, transform 16-float invertible, meshHash matches, edgePolylines ≤20000, edges/faces ≤20000 each, volume ≥0, area ≥0.
- Mass properties (`volume`, `area`) come from the OCCT kernel via `tools/serve.py` `/api/part/rebuild`.
- Display mesh is separate from exact solids — `SOLIDDETACH` converts a native object to a plain editable mesh; undo restores it.

**How referenced from the scene:**
- The `Renderer` (`src/renderer.js`) checks `e.solid` to decide whether to render as shaded edges/wireframe or as mesh.
- `is3DDocument(doc)` in `src/app.js` detects a 3D doc if: `doc.part` has features, `doc.production` has spatial constraints, or `doc.entities` have `e.solid`.
- Without the local kernel, saved parts open read-only with their cached display mesh; rebuild requires the local server.

## 2. Drawing sheets / layouts / viewports today

**Drawing document** (`K.Drawing`):
- `entities` array of drawing entities, each with `id`, `type` (LINE, POLYLINE, CIRCLE, ARC, ELLIPSE, SPLINE, POINT, HATCH, TEXT, MTEXT, DIMENSION, TABLE, LEADER, INSERT, MESH), `layer`, `color`, `visible`, `locked`, `linetype`, `lineweight`, `properties`.
- `layers` array: `[{id, name, color, visible, locked, linetype, lineweight}]`. Layer `0` is always present.
- `units`: `'unitless'`, `'mm'`, `'cm'`, `'m'`, `'in'`, `'ft'`.
- `currentLayer`: the layer new entities are drawn on.
- `selection`: `Set` of entity IDs currently selected.
- `undoStack` / `redoStack` — atomic history; each user action is one undo step.

**Paper space / viewports:**
- The app currently has a single viewport model space; no multi-viewport paper space layout is implemented natively.
- ViewCube and navigation (click faces/edges/corners, rotation arrows, Home) orbit/pan/zoom/fit.
- `setView('top'|'front'|'right'|'left'|'back'|'bottom'|'iso')` programmatically sets camera view.
- `fit()` fits all entities to viewport.

**DXF exchange** (`src/exchange.js`):
- Reads ASCII DXF R12+/UTF-8 or UTF-16LE.
- Preserves layers, colors, linetypes, lineweights.
- Entities translated: LINE, POLYLINE, CIRCLE, ARC, ELLIPSE, SPLINE, HATCH, TEXT, MTEXT, DIMENSION (linear/angular/radius/diameter), TABLE, LEADER, INSERT, MESH.
- Unknown records are kept via `999` comments; unsupported imports report rather than silently discard.
- Export writes the supported AC1015/R2000 subset; unknown records preserved.
- Dimension objects have `kind` (linear/angular/radius/diameter) and `measureAxis` for aligned dimensions.

## 3. Assembly today

**Component representation:**
- Assemblies use `INSERT` entities to represent component instances.
- Each `INSERT` has a `transform` matrix (4×4) positioning the part in assembly space.
- The same part (same `INSERT` reference) can be inserted multiple times — editing the part updates all instances.

**Constraints:**
- **Sketch constraints** (planar): horizontal/vertical/coincident/parallel/perpendicular constraints on sketch entities. Managed via the `PARAMETRIC` ribbon / `src/constraints.js`.
- **Spatial (3D) constraints**: managed via `src/spatial-constraints.js` — mate/coaxial/slider/planar/ball types. These are bounded numerical solvers, not general deformable/contact engines.
- Production constraints also exist (`src/production.js`).

**Bodies/bodies browser:**
- The explorer tree has sections: `Bodies`, `Sketches`, `Components`, `Constraints`.
- Bodies are rendered entities with `e.solid` (native OCCT) or `type: 'MESH'`.
- Components count `INSERT` entities.

**Positioning:**
- Transform per body: 4×4 matrix. Applied via `K.Geo.transform` in the renderer.
- `input(e)` in `src/kernel.js` validates that selected entity is a native OCCT solid (not a mesh).

**Existing limitations:**
- No explicit "assembly" file format beyond the general `.kcad` format with `INSERT` entities.
- No native B-rep assembly structure (e.g., STEP AP224) — assemblies are plasmid `.kcad` files with INSERT references.
- DXF export of assemblies exports INSERT as block references; downstream CAD may interpret them differently.

## 4. Kernel API

**Local server** (`tools/serve.py`):
- Required for native B-rep operations and projection/section queries.
- Started with `python3 tools/serve.py --open`.

**Endpoints:**
- `POST /api/part/rebuild` — rebuild a part feature tree. Body: `{part: serialized PartDocument, tolerance: number}`. Response: `{result: {...}, error: string|null, bodies: [...]}`. Used for all part feature recompute (extrude, revolve, sweep, loft, fillet, chamfer, shell, pattern, mirror, workplane, workaxis, hole).
- `POST /api/kernel` — generic OCCT operations. Body: `{op, inputs[], params{}, tolerance}`. `op` examples: `'extrude'`, `'revolve'`, `'sweep'`, `'loft'`, `'boolean'`, `'fillet'`, `'chamfer'`, `'section'`. Inputs are native solid entities. Returns `{result: {provider:'OCCT', valid, brep, volume, area, edges, faces, edgePolylines, solidCount, tolerance, mesh}}` or `{error: string}`.

**JSON conventions:**
- All server communication uses `Content-Type: application/json`, `X-Axion-Client: 1` header (the legacy `X-Kestrel-Client` header is still accepted for transition).
- Errors: HTTP 429 (single-slot worker collision), HTTP 400+ with JSON `{error: "..."}`. Successful: `200` with `{result: {...}}`.
- The worker is single-slot: concurrent requests are queued (`this._queue` in `src/app.js`).

**Error reporting:**
- Invalid kernel results are rejected **before** committing an undoable change (checked in `operate()` at `src/kernel.js:82-93`: every output is validated; a failed result never partially slices a drawing).
- If `doc.revision !== revision` (drawing changed while kernel working), error thrown: "Drawing changed while the kernel was working. No stale result was applied; retry the operation."

## 5. Projection options

**Goal:** Produce 2D views (visible/hidden edges) from a 3D solid.

**Approach A: OpenCascade HLR**
- `HLRBRep_Algo` / `HLRBRep_PolyAlgo` — hidden-line removal algorithm.
- **Availability:** Through CadQuery (`cq.query('outer').val()`) or direct OCC Python API. Confirmed working in the installed CadQuery/OCCT version.
- **Quality:** Analytic edges (lines, arcs, circles, ellipses, splines) when the underlying geometry is analytic; otherwise approximated by polylines.
- **Performance:** Can be slow on complex parts with many faces/edges; typically a few seconds for a bracket-like part.
- **Output format:** Set of 2D line segments classified as `visible`, `hidden`, `center`. Each segment can be a line, arc, circle, ellipse, or spline.

**Approach B: CadQuery/exporters**
- Use `cq.Workplane().faces().wires()` etc. to extract edges, then project onto a plane.
- **Quality:** Produces polylines (dense sampling) unless the edge is inherently analytic. May miss tangency continuity.
- **Performance:** Fast for simple parts; may degrade on organic shapes.

**Approach C: Renderer-based (existing)**
- Render the solid from the desired orientation, then read back the framebuffer — but this gives pixel data, not vector curves, and depends on GPU/WebGL capabilities.

**Recommendation for TASK-2:**
- Stage A: Use OpenCascade HLR (`HLRBRep_Algo`) via the `/api/kernel` endpoint, returning visible/hidden edges as lines/arcs/circles/ellipses/splines, with fallback to dense polylines.
- Document which edges are analytic vs. polyline-derived.
- Stage B (optional): Add section view hatching from the section plane intersection.

**Projection API design** (for `tools/serve.py`):
- `POST /api/project-view` — body: `{solid, orientation: 'Front'|'Top'|...`, projectionType: 'HLR'|'polyline'}`.
- Response: `{visible: [{type:'line'|'arc'|'circle'|'ellipse'|'spline', start, end, color}], hidden: [...]}`, or fallback `{polylines: [[x,y,z],...]}`.

## 6. Section views

**How to create a section:**
- Define a cutting plane (point + normal, or two points + direction).
- Intersect the solid with the plane → a B-rep `facedirection` + wire geometry.
- Extract the outer wire profile → a 2D polygon (possibly with holes).
- Generate hatch pattern for the section face.

**Data needed from the kernel:**
- Section plane point + normal.
- Section face outline as lines/arcs/circles/ellipses (prefer analytic) or polylines.
- Hatching boundary (outer wire + inner wires for holes).

**API design** (for `tools/serve.py`):
- `POST /api/section-view` — body: `{solid, plane: {origin, normal}}` or `{cuttingLine: [{x,y,z}, {dx,dy,dz}]}`.
- Response: `{outline: [{type, start, end, color}], holes: [[{type, start, end, color}], ...], boundingBox: [min, max]}`.

**Quality considerations:**
- Analytic edges preferred; polyline fallback documented.
- Hatching pattern should use the existing layer/hatch infrastructure from `src/exchange.js`.

## 7. Assembly components: representation options

| Option | Description | Pros | Cons |
|--------|-------------|------|------|
| **Embedded INSERT** (current approach) | Each component is an `INSERT` entity with a transform matrix. Same part inserted multiple times shares the same `INSERT` reference. | - No new file format needed.<br>- Editing the part updates all instances.<br>- Works with existing DXF/DWG export.<br>- Browser tree already shows components. | - No explicit assembly structure in the file.<br>- STEP export may not preserve assembly hierarchy.<br>- Interference check must work on transformed copies. |
| **Reference to external part file** | INSERT points to an external `.kcad` file path. | - Decouples part geometry from assembly.<br>- Could enable lightweight assembly viewing. | - Requires file-system path management.<br>- Editing the part requires opening the external file.<br>- Not supported by current `.kcad` loaders (no path field in old versions). |
| **Reference to part inside same project** | INSERT references a part stored elsewhere in the same `.kcad` project, by ID. | - Keeps everything in one file.<br>- Easier than external references.<br>- Still allows shared parts. | - Requires new fields in `.kcad` (optional, backward-compatible).<br>- Slightly more complex persistence. |

**Recommendation for TASK-2:** Stick with **embedded INSERT** (option 1) as the primary mode, since it requires no format change, works with existing tools, and the task explicitly says "optional new fields only; old `.kcad` version 2 files still open." If a later phase needs external references, they can be added as optional fields.

## 8. BOM (Bill of Materials)

**Data needed per component:**
- Item number (1..N in assembly order, unless user reorders).
- Part number (the part's `name` or a custom `partNumber` parameter).
- Name (part description, from the part's `name` or `parameters`).
- Material (from part `parameters` or a custom field).
- Quantity (count of identical-part instances in the assembly).
- Mass (optional: part density × volume; computed from the kernel if cheap).

**Where stored:**
- Currently, there is no centralized BOM data structure. Each part's mass properties are available via `doc.bodies()` + density from parameters.
- Proposal: Add optional fields to the assembly's `.kcad` metadata or to each `INSERT` entity: `partNumber`, `material`, `description`. These would be `optional` — old `.kcad` v2 files still open without them.

**BOM generation:**
- Iterate assembly `INSERT` entities, group by part `partNumber`/`name`, count instances, compute total mass (sum of part volume × density).
- Output columns: **Item, Part number, Name, Material, Qty** (and optionally **Mass**).

**BOM table on drawing:**
- Created as ordinary drawing entities (TABLE or grouped TEXT/MTEXT entities) so they export to DXF.
- Positioned by the user; item numbers 1..N follow assembly order unless reordered.
- Balloons (position numbers) attached to views via leaders.

**CSV export:**
- Straightforward: rows of the BOM table data, comma-separated.
- XLSX only if the repo already has a writer; do not add heavy dependencies.

## 9. Risks, open questions, and proposed ordered implementation plan

### Risks
- **Kernel availability:** Without the local OCCT server, section views and HLR projections cannot be generated — must show clear "kernel unavailable" message and fallback to display mesh.
- **Associativity scope:** Stage A (snapshot views) is feasible; Stage B (mark views out-of-date on feature history change) is best-effort and may require storing feature hashes.
- **DXF linetypes/hatching:** Ensuring hidden-line linetypes and section hatching export correctly through the existing DXF pipeline is non-trivial; may need to map to standard AutoCAD linetypes (`Continuous`, `Hidden`, `Phantom`).
- **BOM uniqueness:** Identifying "identical parts" may be tricky if part numbers are not explicit; may need to rely on matching geometry (expensive) or explicit part numbers.

### Open questions
- Should section views include automatic hatching, or just the outline? (User can add hatch manually via existing tools.)
- Should the BOM be stored in the drawing document or the part document? (Drawing seems more appropriate since one assembly can have multiple drawings.)
- What is the fallback when the kernel is unavailable for section/projection? (Display mesh wireframe + manual tracing note.)
- How to handle "identical parts" in BOM without explicit part numbers? (Use a hash of the part's feature tree or solid BREP.)

### Proposed ordered implementation plan (small independently testable steps)

| Step | Description | Deliverable |
|------|-------------|-------------|
| **0.5** | Write `docs/DRAWING-ASSEMBLY-ANALYSIS.md` (this file). | Analysis document approved. |
| **1** | Add optional `partNumber` / `material` fields to `PartDocument` and `INSERT` entities; ensure backward compatibility (.kcad v2 still loads). | `docs` updated; `src/part-document.js` minor diff; `src/app.js` read-only changes. |
| **2** | Add `POST /api/section-view` endpoint to `tools/serve.py` — takes solid + plane, returns outline + holes as lines/arcs. | Server endpoint; kernel test (skipped if CadQuery missing). |
| **3** | Add `POST /api/project-view` endpoint — takes solid + orientation, returns visible/hidden edges (HLR preferred, polyline fallback). | Server endpoint; visual preview in `--previews`. |
| **4** | Add BOM generation in the Assembly workspace: iterate INSERT entities, group by part, count instances, compute mass. | `src/assembly-*.js` or new modules under `tools/`; test: BOM of assembly with repeated parts. |
| **5** | Add BOM table placement on drawing sheet: create TABLE entities or TEXT/MTEXT groups; position by user; associate balloons with leaders. | Drawing command; test: assembly drawing with views, balloons, BOM table; DXF export keeps table readable. |
| **6** | Add `Update BOM` command to refresh BOM after assembly changes. | CLI command; test: change a part, run Update BOM, quantities update. |
| **7** | Stage B (optional): mark views as out-of-date when source body's feature history changes; add hash-based invalidation. | Feature flag; test: modify part, Update View marks view stale. |

**Stop after Phase 0 and wait for confirmation.** This document is the prerequisite for all subsequent phases.

---

*End of TASK-2 Phase 0 analysis.*
