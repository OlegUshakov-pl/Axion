# TASK-3 Phase 0 — Sketch workflow analysis (no code changes)

> Historical document: names and line references describe the pre-migration
> KestrelCAD codebase, now named Axion. `src/` paths are now under `web/src/`.

Analysis date: 2026-12-01. Repository: `OlegUshakov-pl/KestrelCAD` (MIT).
Scope of this phase: **analysis only**. No source file, test, doc other than this
file, `.kcad` sample, `Kestrel-CAD.html`, or build artifact was modified. Only
`docs/SKETCH-WORKFLOW-ANALYSIS.md` was added.

## 0. Method and baseline

Facts below are read from the actual code in this checkout (paths + line
references), not from the task description. Where the task wording and the code
disagree, that is called out explicitly.

**Baseline verification (before).** Hard rule 5 says `python3 tools/verify.py`
must pass as before. In this Windows environment `python3` resolves to a system
Python 3.15 **without CadQuery**; the repo-local `.venv` (Python 3.14) has
**CadQuery 2.8.0 + OCP**. `tools/verify.py` requires the native kernel
(`tests/acis.test.py` does `import cadquery`, `tests/...*.test.py` native
suites), a Chromium for Playwright, and UTF-8:

```powershell
$env:CHROMIUM_PATH="$env:LOCALAPPDATA\ms-playwright\chromium-1255\chrome-win64\chrome.exe"
$env:PYTHONUTF8="1"
.\.venv\Scripts\python.exe tools/verify.py        # or `python3` where CadQuery is installed
```

- With system `python3` (no CadQuery): every JS suite + the standalone build
  pass; `tests/acis.test.py` fails `ModuleNotFoundError: No module named
  'cadquery'`. The optional-kernel contract (rule 4) says this must not block
  sketching; `tools/part_worker.py` / `tools/kernel.py` already return the
  clear error `"Optional OpenCascade engine is not installed. Install
  requirements-kernel.txt locally."`, but `tests/acis.test.py` itself does not
  `skip`, so **full `verify.py` requires CadQuery**.
- With `.venv` + `CHROMIUM_PATH` + `PYTHONUTF8=1`: **`RESULT 1754 passed; 0
  failed across 90 suites.`** (exit 0). Committed `VERIFICATION.md` says
  1754/0; `docs/INVENTCRAFT-ANALYSIS.md` baseline said 1739/88 before TASK-2.)
- `tools/verify.py` **writes generated artifacts**: `build-info.json`,
  `VERIFICATION.md`, `tests/results/*`, rebuilds `Kestrel-CAD.html`, and a run
  left `tests/fixtures/external.dxf`, `tests/fixtures/font-external.dxf`, and
  `examples/*.kcad` modified in my run; these were restored. `fingerprint()`
  (`tools/quality.py`) only hashes `index.html`, `requirements*.txt`, `src/`,
  `tools/`, `.github/workflows/`, `third_party/`, root `tests/`, so a new
  `docs/` file does not affect verification.
- `tools/verify.py` runs `node tests/*.test.js`, `tests/*.test.py`,
  `tests/*.browser.py`, `tests/*_interop.py`, `tests/browser.test.py`, then
  `tools/build.py`. **`inventcraft/` is never scanned**: `fingerprint` does not
  include it, `tools/build.py` only reads `index.html` + `src/`, and test
  globs are rooted at `tests/`, not `inventcraft/tests/`. No nested `.git`
  exists inside `inventcraft/`. (Hard rule 7 satisfied today; keep it that
  way.)

---

## 1. Existing 2D sketching / parametric tools (what the "Parametric" ribbon provides today)

### 1.1 Where it lives

- **Ribbon**: a `Parametric` tab/group is built in `src/constraints-ui.js:8`
  (`U.groups.Parametric = …`), remapped to the visible **`SKETCH`** tab as
  **`CONSTRAIN` + `DIMENSIONS` + `INSPECT` + `EXAMPLE`** in
  `src/fusion-ui.js` (`U.groups.SKETCH = rename([...take('Home'), ...take('Parametric')], …)`).
  Alias `Parametric → SKETCH` (`src/workspaces.js`). In **Model** workspace
  `SKETCH` is one of the tabs (`src/workspaces.js` `MODEL.tabs`). A contextual
  **`FINISH SKETCH`** tab already exists (`src/fusion-ui.js`,
  `U.groups['FINISH SKETCH']`, `finish-tool`/`close-tool`/`cancel-tool`) but is
  for 2D drawing tools, **not** a separate part-sketch mode.
- **Commands** (`src/constraints-ui.js:5-7`): `constraint-add` `GEOMCONSTRAINT`,
  `constraint-manage` `CONSTRAINTS`, `parameter-edit` `PARAMETERS`,
  `constraint-solve` `SOLVE`, `constraint-toggle` `CONSTRAINTMODE`,
  `constraint-hints` `SHOWCONSTRAINTS`, `constraint-clear` `DELCONSTRAINT`,
  `constraint-demo` `PARAMDEMO`, plus quick geometry commands `gc-horizontal`,
  `gc-vertical`, `gc-coincident`, `gc-parallel`, `gc-perpendicular`,
  `gc-tangent`, `gc-concentric`, `gc-equal`, `gc-fixed`.
- **Solver module**: `src/constraints.js`, exposed as `K.Constraints`
  (`solve`, `enforce`, `add`, `validate`, `state`, `TYPES`, `convertUnits`,
  `copyInto`, `removeReferences`) + `K.Expressions` (`evaluate`, `parameters`,
  `identifier`). **No `eval`, bounded.**
- **UI**: `src/constraints-ui.js` (`installConstraintsUI`): constraint dialogs,
  parameter table, constraint manager, solver report (`reportHTML`),
  **constraint glyphs** drawn on `drawOverlay` (`H V FIX ● ∥ ⊥ = ◎ T` + dimension
  text), a `constraint-hints` toggle, `units`, `suppressed`, max 128 shown.

### 1.2 Supported constraints (exact, `src/constraints.js:35` `TYPES`)

**21 constraint types** (the `docs/PART-MODELING-PLAN.md` note "24" is stale;
count is 21). Arity in parentheses:

- Geometric (non-dimensional): `horizontal`(1) `vertical`(1) `coincident`(2)
  `fixed`(1, point target) `fix-entity`(1, full-entity target) `parallel`(2)
  `perpendicular`(2) `collinear`(2) `equal`(2, line-length or circle-radius)
  `concentric`(2) `tangent`(2, line-circle or circle-circle, `internal` flag)
  `point-on-line`(2) `point-on-circle`(2) `midpoint`(2) `symmetric`(3).
- Dimensional (driving only): `distance`(2) `distance-x`(2) `distance-y`(2)
  `radius`(1) `diameter`(1) `angle`(2, degrees). `value` is a **number or a
  safe expression string** referencing named parameters; `distance`/`radius`/
  `diameter` must be `> 0`; angle wrapped. Units scaled by `P.MM`
  (`unitScale`), constraint `units` vs document `units`.
- `suppressed` on any constraint. `fixed` stores `target`; `fix-entity` stores
  full `target`; both auto-captured in `Constraints.add` (`constraints.js:149`).
- **No `Smooth`/G2, no `Equal`-radius-arc variant beyond conics, no
  driven/reference dimension, no `distance_z`, no `ground`, no `distance_pl`,
  no `radial_gap`, no `offset` constraint, no per-constraint `name`.** (TASK-3
  Phase 3 asks for `Smooth (G2) if feasible` and **driven** dimensions;
  compare InventCraft §8.)

### 1.3 Which entities can be constrained

`constraints.js:43`: `LINE`, `POLYLINE`, `CIRCLE`, `ARC`, `POINT`, **non-solid**,
on **one saved plane** (`parametric.plane`). Polylines must have straight
segments (`bulges ≤ 1e-12`); conics must be **circular and parallel to the
plane** (1e-7); constrained geometry must lie on the plane (`|q.z| ≤ 1e-6`).
No `ELLIPSE`, `SPLINE`, `TEXT`, `DIMENSION`, `HATCH` in the planar solver.
Anchors: `start`, `end`, `mid`, `center`, `position`, integer vertex index;
`segment` index for polylines. Limits: ≤256 constraints, ≤512 scalars total,
≤160 solver variables, expression ≤512 chars / ≤256 tokens / depth 48 / ≤16
args, ≤128 parameters, ≤48 dependency depth, values `|v| ≤ 1e12`. Locked-layer
entities are removed from unknowns; `fixed`/`fix-entity` eliminated from `x`.

### 1.4 How the solver works (`constraints.js:67-147`)

- `compile(doc,s)` → residual `parts(c,x)`, unknown vector `x`, `apply(x)`.
  Geometry mapped to **local 2D on `parametric.plane`** (`P.frame`, inverse);
  per-entity scalars: `POINT` 2, `LINE`/`POLYLINE` 2/pt, `CIRCLE` 3 (cx,cy,r),
  `ARC` 5 (cx,cy,r,startAngle,endAngle). **Numerical normalization**: `origin`
  = bbox center, `scale` = max(1, span, radius); units scaling; **scale-invariant
  residuals**. `ARC` angles free (not normalized to range; `sweep` used).
- `solve(doc,{apply,maxIterations=80,timeLimit=1500})`:
  **Levenberg–Marquardt damped least squares**; **numeric central-difference
  Jacobian** (`h=1e-6·max(1,|x|)`); **normal equations** + custom Gaussian
  elimination (`linear`); damping `λ·(diag + 1e-3)`, `λ` ×10/÷3; iterate
  ≤ `min(200, maxIterations)`, converge `max|residual| ≤ 1e-8`, time cap;
  **deterministic seeding** at coincident points (`1e-4·sin((i+1)·2.399963)`,
  golden angle); `valid()` rejects non-finite/exploding/negative radius;
  **no partial apply** (`apply` only if `converged`).
- **`rank()`** (Gaussian elimination, pivot 1e-7) → **`degreesOfFreedom =
  variables − rank`**, **`redundantEquations = equations − rank`**,
  **`conflicts`** (per-constraint residual > 1e-8, sorted),
  `maxResidual`, `iterations`, `equations`, `variables`.
- **status**: `inactive` (no active constraints) / `under-constrained` /
  `fully-constrained` (`n − rank == 0`) / `failed-to-converge`. **Local
  Jacobian rank, not proof of global independence**; unreferenced geometry not
  counted (`constraints-ui.js:11` honest note). `constraintReport` stored on
  doc. **No per-entity DOF coloring; no null-space output** (unlike
  InventCraft `_analyse_freedom`).
- `enforce(doc)`: runs `solve`, sets `doc.constraintReport`, **throws on
  non-convergence → `Drawing.transaction` rolls back** (`model.js:163-187`).
- **Drag-with-solver for part sketches is not yet wired** in the part sketch
  editor; the Drawing workspace drags entities then `enforce`s inside
  `transaction`. (`app.js` `gripAt`, `snapPoint`, `transaction`.)

### 1.5 Dimensions / parameters

- Dimensional constraints are the dimension types above; **driving only**.
  `value` = number | safe expression. Safe grammar (`constraints.js:10-28` +
  Python mirror `tools/part_model.py:61-151`): `+ - * / ^`, parens, comma,
  functions `abs sqrt sin cos tan asin acos atan atan2 min max pow round floor
  ceil hypot`, constants `pi e deg`; **no member access, no string funcs, no
  eval**; identifiers `^[A-Za-z][A-Za-z0-9_]{0,47}$`, reserved rejected.
- **Named parameters** `parameters: [{name, expression}]`, ≤128, memoized,
  **cycle detection**, depth 48. `K.Constraints.parameters`. **Part-level
  named params**: `PartDocument.parameters`, `setParameter`, `scope()`,
  `resolve()` (`src/part-document.js`); feature numeric fields accept the same
  grammar; `METADATA_KEYS` not resolved.
- **`dN` hoisting**: `PartDocument.dimension(sketchId,constraintId,name)`
  (`src/part-sketches.js:74-95`) names a dimensional constraint `dN`, adds it
  to `part.parameters`, sets `constraint.value = name`. Server
  `tools/part_sketch.py:hoist_dimensions` (`DIMENSION_TYPES = distance,
  distance-x, distance-y, radius, diameter, angle`) **also** hoists numeric
  values into `dN`. `docs/FEATURE-HISTORY.md`.
- **No driven/reference dimension, no `distance` to point-on-plane, no
  dimension `name` distinct from the hoisted parameter, no `flip` on angle,
  no label offset persistence** (glyphs are placed by layout, not stored).

### 1.6 How it is stored in the project

- **Drawing-level parametric sketch** (one plane per Drawing):
  `doc.production.parametric = { enabled, units, plane, parameters, constraints
  }` (`constraints.js:37`, `src/production.js`, `model.js` `validate` calls
  `K.Constraints.validate`). `plane` = `{origin,x,y}` frame (`P.frame` → 4×4,
  z = x×y); captured from `production.ucs`. Persisted in `.kcad`; `suppressed`,
  `value`, `target`, `internal` preserved; **unknown keys preserved by
  structure but not validated**; v1/v2 projects have no `parametric` and still
  load.
- **`production.spatial`** separate **3D** system `src/spatial-constraints.js`
  (24 types, `hinge`/`slider`/`fastened`, joint limits/drives, `version:1`) —
  **not** used by sketches; hard rule 1 says don't alter it.
- **Construction geometry**: **no per-entity `construction` flag.** Construction
  is a **layer** (`construction` layer + `linetype:'Center'`, `app.js`,
  `production.js` defaults); hidden/locked layers excluded from picking;
  hatch/profile ignore only `DIMENSION`, not "construction". Part sketches have
  no construction flag. (TASK-3 Phase 2.6 needs it.)

---

## 2. Existing 3D view and picking

### 2.1 Camera & viewport (`src/math.js`, `src/renderer.js`, `src/viewcube.js`, `src/app.js`)

- `K.Camera` (`math.js:132-171`): **orbit yaw/pitch around `target`**; `right`
  horizontal, `up = n × right`, `direction = n`; **orthographic default**,
  **perspective 40°**; `project()` → screen `[x,y,z∈0..1]`; `ray(x,y)`;
  **`unproject(x,y,z)` intersects a world-Z plane `z`** (not arbitrary plane!);
  `pointOnView` (view-plane); `pan`, `zoomAt`, `setView(name)`
  (`top bottom front back right left iso`, `iso=[-48,32]`); `fit`;
  serialize/restore (`target,zoom,yaw,pitch,perspective`); `zoom` clamped
  1e-7..1e7; `K.Math.basis(normal)` → orthonormal `{x,y,n}`;
  `lineIntersection`, `segmentDistance`, `triangulate`, `inside`, `faceNormal`.
- **Viewport**: canvas + **WebGPU with Canvas2D fallback** (`src/renderer.js`);
  `app.js` `eventPoint`, `hit()`, `SpatialIndex` (`model.js`, screen-space
  grid, `near` 13px, hit 9px); grips; `drawOverlay`.
- **ViewCube** (`src/viewcube.js`): SVG; `PRESETS` = same as `Camera.setView`;
  faces/edges/corners; `basisFromDirection` (`right` horizontal, `up=n×right`);
  **quaternion slerp**; `plane_picker`-style hooks not present. `look-at`
  command + nav button currently **only move `camera.target`**, **not**
  re-align normal (`app.js:2530`, `fusion-ui` `look-at`). `setView` aligns
  normal to world axes; **no `setViewToPlane(frame)` yet**. (TASK-3 Phase 1
  needs `Look At` re-align to sketch plane; InventCraft `eye_side` /
  `reversed_plane`.)
- **UCS**: `production.ucs = {origin,x,y}`; `P.frame(ucs)` → 4×4; `toWorld`/
  `toLocal`. **UCS ≠ separate sketch mode;** sketch-on-plane reuses UCS frame
  for part sketches. Undo/redo unaffected by camera.

### 2.2 Picking faces/edges (`app.js`, `src/kernel.js`, `tools/kernel.py`, `tools/part_model.py`)

- **2D hit**: `hit(p)` returns nearest entity by screen distance + depth;
  `selectionKind` filter `body|face|edge|vertex` (part-* commands set it);
  `enclosingBoundary(p, allowEdge)` region pick (§6); **`partSelectedRef`**
  output `{kind:'face'|'edge'|'vertex'|'body', entity, index, id, fingerprint}`.
- **Native body** (`type:'MESH'` + `solid`, `src/kernel.js`): `solid` =
  `{provider:'OCCT', brep(base64), transform(16), meshHash, version, volume,
  area, solidCount, tolerance, edges, faces, edgePolylines, triangleFaces}`;
  **meshHash** FNV integrity (mesh-only edits rejected); display mesh separate
  from authoritative B-rep.
  - **Face picking**: `partFaceAt` uses `solid.triangleFaces` (triangle→face
    map from `kernel.py face_triangle_map`, exact; `null`→not pickable) +
    screen barycentric depth; `hoverFace`. `solid.faces[]` row = `{index,
    type, area, center, id, fingerprint}`. **`geomType` string** e.g. `PLANE`,
    `CYLINDER`, `CONE`, `SPHERE`, `TORUS`, `BSPLINE`, `PLANE`-surface etc.
  - **Edge picking**: `partNearestRef` nearest `solid.edgePolylines` sample
    (12px); `solid.edges[]` = `{index,type,length,center,id,fingerprint}`;
    `edgePolylines` sampled (LINE 2 pts, else ≤256).
- **Planar face identification**: **not enforced in JS**. Kernel knows
  `geomType()=='PLANE'`, but JS `solid.faces[].type` is just passed through;
  `part-ui` `part-sketch` on face **does not check `type==='PLANE'`**; plane
  frame is **computed in Python** `tools/part_sketch.py:plane_frame`, not
  exposed to JS. (InventCraft `plane_from_face` + `"That face is not flat -
  pick a planar face."`.)
- **How a body's face is described** (topology identity, `tools/part_model.py`):
  `face_fingerprint = {type, area, center, local(position in body bbox,
  rounded 4), normal, owner, roles}`; `edge_fingerprint = {type, length,
  center, local, axis(tangentAt(0)), owner, roles}`; **stable id** =
  `f-`/`e-` + sha256(fingerprint)[:10] + dedupe suffix; `resolve_refs`:
  **id → tolerant `best_match` (`local` ≤0.16 / center ≤5, size tol, axis
  penalty, owner/roles bonus, hint) → explicit index last resort → error
  `Lost face reference … no matching topology after rebuild.`** Reference may
  store `{id, fingerprint, owner, roles, index}`. **No formal OCC persistent
  topological naming**; `docs/PART-MODELING.md` + TASK-3 out-of-scope.
  **No plane equation (n·x = d) is stored for faces**; plane derived on demand
  (`center` + `normal` + `K.Math.basis` / Python `plane_frame`).
- **`K.Kernel.profile(e)`** (separate from part profiles): `CIRCLE→circle`,
  `ELLIPSE→ellipse`, `POLYLINE`/`LINE→polyline(+bulges,normal,closed)`; throws
  for splines/meshes. Used by **native SOLIDS** extrude/revolve on selected 2D
  entities, **not** by `part.sketches`. `N.wire` (`tools/kernel.py`) adds
  exact arcs/bulges + `spline`.

---

## 3. Is there any "sketch on a plane" concept today?

**Partly, but not a full sketch mode.** Three distinct things exist:

1. **Drawing workspace 2D** on a single plane (`production.parametric.plane` /
   `production.ucs`); `src/part-sketch-ui.js` note "Do not change Drawing
   workspace". Drawing entities are **3D points projected to the current UCS**
   (`P.toWorld/toLocal`); constraints require coplanar geometry.
2. **Part sketches** `part.sketches[]` (`src/part-sketches.js`, persisted under
   optional `part` in `.kcad`; `tools/part_sketch.py`): `{id, name, plane,
   entities[], constraints[], projected[]}`; `addSketch`, `addSketchEntity`,
   `addSketchConstraint`, `setSketchPlane`, `solveSketch`, `profileRef`,
   `projectGeometry`, `dimension`. **No separate sketch *mode*; `PART SKETCH`
   opens a modal dialog (`partSketchEditor`, `src/part-sketch-ui.js`), not
   in-viewport sketching; no view animation; no origin object; no construction;
   no auto-constraints; no snapping inside the editor.** `PART EDIT SKETCH`
   (`part-sketch-edit`) reopens it.
   - **Plane** `plane`: `{type:'xy'|'xz'|'yz'}` **or** explicit
     `{origin,x,y}` (`type:'workplane'`) **or** `{type:'face', body, face}`.
     `src/part-sketches.js explicitPlane` handles **only xy/xz/yz + explicit
     origin/x/y** and **throws** for `workplane`/`face`; `solveSketch` needs
     an explicit frame. **Python `plane_frame`** handles all kinds incl.
     `face` + `workplane`. JS `part-sketch-ui.frame` has fallbacks. **Created
     face-sketch `{type:'face',…}` currently cannot be solved in JS and needs
     the kernel for `plane_frame`.**
   - **Entity types**: `POINT LINE POLYLINE CIRCLE ARC` (part sketch);
     `≤256` entities; `ENTITY_TYPES`. (Drawing has more; part editor buttons
     add rectangle/circle/line/point; `ARC` supported by engine not editor;
     `ELLIPSE`/`SPLINE` not in part sketches.)
   - **`part-sketch-ui` `planeOptions`** already lists `xy/xz/yz/workplane/
     face`, but **`ORIGIN` names are `xy,xz,yz`** and origin normals are the
     §1 `xz` caveat; `collect()` resets `workplane`/`face`. 
3. **Construction/feature types**: `PartDocument.TYPES` already includes
   **`sketch`, `workplane`, `workaxis`**; `part-sketch` creates sketches
   outside `features`, **not** as `feature.type=='sketch'`; `workplane`/
   `workaxis` features store `{plane,...}` / axis and rebuild as construction
   (no solid; `part_model.apply_feature` `kind in ('sketch','workplane',
   'workaxis')`), stored `workplanes`. `PART WORKPLANE`/`PART WORKAXIS`
   (`part-ui.js`) currently only **store explicit `{origin,x,y}` work plane**
   (origin+XY axes from input; `origin` from UCS or picked face); **no
   offset/angle/3-point/midplane/tangent construction, no axis-through-edge,
   no work point.** `part-sketch-ui` `plane.type=='workplane'` reads it.
   (TASK-3 Phase 4.7 optional work features.)
4. **`production.ucs`** separate UCS, not a sketch.

**Origin today**: **no first-class `Origin` object.** `K.Math.basis`,
`P.frame`, `K.Geo`, `production.ucs`, `part-sketches.PLANES`, Python
`ORIGIN_PLANES`, `InventCraft STANDARD_PLANES`, and `ensure_origin_point`
(InventCraft) exist, but KestrelCAD has **no `Origin` folder (XY/YZ/XZ planes +
X/Y/Z axes + center point, hideable), no per-sketch origin/axes, no model
browser Origin section for parts.** `app.js` `renderBrowserTree` `browserExpanded`
has `'origin'` key but **no `section('origin',…)`**; part adds Bodies/Sketches/
Work planes/Parameters. (TASK-3 Phase 1.1.)

**Profile source for native solids today** (two paths):
- **Native SOLIDS** (`SOLID EXTRUDE/REVOLVE`, `src/kernel-ui.js`, `K.Kernel.
  profile`): user **selects closed 2D entities** (CIRCLE/ELLIPSE/POLYLINE/LINE
  on a plane; holes = later profiles; `N.profile`; `plane-surface`); **no
  automatic closed-region detection**; `N.wire` validates closed wire. There is
  **no `profile` object**; `N.profile` builds it transiently. (Drawing hatch
  region `enclosingBoundary` is separate.)
- **Part features** (`PART EXTRUDE/REVOLVE/...`, `src/part-ui.js`,
  `tools/part_model.py`, `tools/part_sketch.py`): feature `params.sketch` +
  `params.profile` index; `S.profiles_for(sketch)` → `extract_profiles`
  (§6); `partSelectionSketch` converts selected 2D entities into a **temporary
  sketch on current UCS**; `profileRef(sketchId,index)={sketch,profile}`;
  `holes` added. `part-extrude` UI currently asks **"Profile index"** number,
  not hover/select region. `part-sketch` `profile` output exists in rebuild
  `sketches[].profiles` but UI doesn't surface region picking yet.

**How a native solid gets its profile (summary):** browser picks closed
2D entity/entities **or** a named `part.sketches[].id` + `profile` index;
JS sends structured JSON; **Python `tools/part_sketch.py` `extract_profiles`**
(or `N.profile`) builds **exact OCCT wires** (`N.wire`), `cq.Face.makeFromWires(
outer, holes)`, then `cq.Solid.extrudeLinear`/`revolve`. **Solver is browser-
side; kernel receives already-solved planar geometry** (`docs/PART-MODELING.
md`, `part_sketch.py` docstring). 

---

## 4. Snaps today (`src/app.js snapPoint`, `src/geometry.js`, `src/math.js`)

**`App.snapPoint(p, z=0, excludeId=null)`** (`app.js:2311-2383`):

- Base world point `camera.unproject(x,y,z)` (world-Z!) / `pointOnView`.
- **OSNAP** (`settings.osnap`, default **true**; `grid-snaps` dialog; toggle
  `OSNAP`): from `K.Geo.geometry(e).snaps`, pick nearest **screen < 11px**,
  `index.near(...,13)`, `excludeId`. **Snap types produced** (`geometry.js`):
  `endpoint`, `midpoint`, `center`, `quadrant`, `insertion` (TEXT), `node`
  (POINT), plus **`intersection`** computed live in `snapPoint` (pairs of
  nearby **coplanar** `LINE`/`POLYLINE` segments, `lineIntersection`, t/u∈
  [0,1], screen <11, ≤40 candidates). **No `nearest`, `perpendicular`,
  `tangent`, `sketch origin`, `apparent intersection`, `extension`.** No
  per-OSNAP-mode toggles; single OSNAP on/off. No snap glyphs/tooltip rendered
  (only `snapTarget` marker, `app.js:4472`); no modifier to temporarily disable
  snaps; no global snap settings beyond `grid-snaps`. (TASK-3 Phase 2 needs
  endpoint/midpoint/center/intersection/nearest/perpendicular/tangent/quadrant/
  origin + alignment inference + glyphs + toggle + settings.)
- **Grid snap** (`settings.snap`, `snapSpacing`, default **100**; `SNAP`
  toggle): rounds world XY to spacing; `renderer.gridSpacing()` adaptive;
  `settings.snapSpacing` synced.
- **Ortho / Polar** (`settings.ortho`/`shift`, `settings.polar`,
  `polarAngle=15`): relative to `tool.points.at(-1)` for
  `line/polyline/move/copy/mirror`; ortho = H/V; polar rounds angle. **No
  angle/length snap increments** beyond polar + **dynamic input**.
- **Dynamic input** (`#dynamic-input`, `renderDynamic`, `commitDynamic`,
  `updateDynamic`, `dynamicSpec`, `dynamicBase`, `app.js:4275-4395`): per-tool
  numeric fields (X/Y, radius/diameter, width/height, minor, offset, factor,
  angle, length); **Enter commits; type-to-enter; Esc blurs; ortho
  interaction**. **No `Tab` to cycle fields explicitly** (browser tab order);
  no "type number while drawing auto-focuses" beyond shown fields. (TASK-3
  Phase 2.5 partially exists.)
- **Construction-line inference / alignment lines**: **not present.**
  `enclosingBoundary` splits at intersections for *regions*, not drawing
  inference. (InventCraft `AXIS_SNAP_DEG=2.5`, `_model_snap_points`,
  `SNAP_PIXELS=10`, `_degree`, `ensure_origin_point`, `_reference_snap_points`.)
- **Auto-constraints while drawing**: **not present** in Drawing or part
  sketch. (TASK-3 Phase 2.4; InventCraft `add_constraint` + drawing helpers.)
- **Snapping inside part sketch editor**: **not present** (modal numeric
  fields). **Snapping onto sketch plane in 3D**: not present; `snapPoint`
  snaps to **world 3D entities projected to screen**; `unproject` uses
  **world Z**. **Cheapest adaptation**: in sketch mode, compute
  `camera.ray(x,y)` ∩ **sketch plane** (origin+normal from `P.frame`), convert
  hit to **local 2D**, run snap logic in **local sketch coordinates** (build a
  snap list from sketch entities + origin + projected reference + model
  points flattened via `to_local`), then map back `toWorld`. A
  `K.Math.basis`-based local frame + ray-plane intersection is sufficient;
  `P.toWorld/toLocal`. (TASK-3 Phase 2 test: snaps on non-XY plane return
  correct world coords.)

---

## 5. Inventor behavior mapping (Phase 1–4)

Status: **exists** / **partial** / **missing**. "Cheapest" = reuse existing
code; no new kernel where avoidable.

### Phase 1 — Origin, model browser, plane selection, sketch mode

| Inventor item | Status | Cheapest in KestrelCAD |
|---|---|---|
| **Origin** folder XY/YZ/XZ planes + X/Y/Z axes + Center point; hideable eye; translucent squares; picking highlights | **missing** | Synthesize from `K.Math.basis`/`P.frame`; reuse `viewcube` styling + `renderer` flat shaded; store per-part `origin` visibility optional; **note §6 XZ normal**. Part `renderBrowserTree` + `browserExpanded`. No kernel. |
| **Model browser** tree Inventor-style; Origin; Sketches; Features; Work features; click select; double-click edit; right-click Edit/Rename/Delete/Visibility/Suppress | **partial** | `renderBrowserTree` + part sections; `FEATURE_KIND`, `data-part-feature-action`, `showContextMenu`, `partSnapshot`. Sketches currently open modal `part-sketch-edit`; need **edit-in-viewport**. Reuse `U.icon`. |
| **Create Sketch** ribbon + shortcut; use selection if origin/work plane/planar face; else "Select a plane or planar face" + highlight valid targets | **partial** | `PART SKETCH` exists; `part-sketch-ui` plane dropdown; `part-selectedRef`. Need plane-pick mode + `PART` shortcut (**`S`** reserved check; `U.tabOrder`); **planar check**; `show_plane_picker` idea. No command registered shortcut yet. |
| After pick: create sketch; **animate view normal to plane, consistent up**; enter sketch mode | **missing** (sketch created; no view change; modal) | `Camera.setView` + new `setViewToPlane(frame)`; reuse `viewcube.basisFromDirection`; InventCraft `reversed_plane`/`eye_side`. Animate via RAF interpolation; remember pre-sketch camera. |
| **Sketch mode UI**: contextual **Sketch** tab groups Create/Modify/Constrain/Pattern/Format/**Finish Sketch** (large green check, right end); not-sketch dimmed/non-pickable except projected | **partial** | contextual `FINISH SKETCH` tab exists (2D); `U.groups`. Need **part-sketch** variant + dimming; projected exception. |
| **ESC** cancels command; ESC idle clears selection; **Finish Sketch** exits | **partial** | `cancel`, ESC key handling, `clear-selection`. Finish-sketch for part mode new. |
| **Look At** (ViewCube face + F6-style) re-align to sketch plane | **partial** | `look-at` + `setView` + ViewCube; need `setViewToPlane`. |
| Sketch plane **grid** (adjustable); sketch origin + axes visible | **partial** | `renderer` grid + `gridSpacing`; `settings.snapSpacing`; need plane-grid + origin/axes overlay. |
| **Edit Sketch** double-click; restores view | **partial** | `timelineDoubleClick`, `part-sketch-edit`; need restore camera + viewport mode. |
| **Persistence**: sketches saved optional new fields; **`.kcad` v2 still opens** | **partial** | `part.sketches`, optional `part`, v1/2/3 load. Add optional fields (§7); Python `validate_sketches` tolerant. |
| Tests: origin-plane transforms; one undo step for create; mode enter/leave no undo change | **partial** | `tests/part-sketches.test.js`, `part-sketch-ui.test.js`; add. **Note XZ normal §6.** |

### Phase 2 — drawing tools + snaps + inference

| Inventor item | Status | Cheapest |
|---|---|---|
| **Create tools**: Line(+chain,+tangent arc by drag), Circle(center), Circle(tangent 3-pt), Arc(3pt,center), Rectangle(2pt,3pt,center), Slot(center-to-center), Polygon, Ellipse, Spline(fit), Point, **2D Fillet**, **2D Chamfer**, Text | **partial/missing in part sketch** | Drawing has line/polyline/rectangle/circle/arc/ellipse/spline/polygon/point/fillet/chamfer (`U.sketchTools`, `app.js`); **part sketch** only `POINT/LINE/POLYLINE/CIRCLE/ARC`. Reuse 2D `Geo` + `K.Constraints`; **do not alter Drawing behavior**. Extend part-sketch entity set. |
| **Modify**: Trim, Extend, Offset, Mirror, Move, Rotate, Scale, Copy, Rect/Circular pattern, Stretch | **exists in Drawing; missing in part sketch** | `U.sketchTools`, `app.js` tools, `G.offset`, `Geo`, `production.stretch`, dynamic-blocks patterns. Reuse for part sketch; trim/extend `src/trim*`, `geometry`. |
| **Snaps**: endpoint,midpoint,center,intersection,nearest,perpendicular,tangent,quadrant,origin | **partial** | §4. Add `nearest/perpendicular/tangent/origin`; snap on **local plane**. |
| **Alignment inference** dotted H/V from existing points + glyph | **missing** | `AXIS_SNAP_DEG` idea; reuse `lineIntersection`; overlay. |
| **Angle/length snap** + **dynamic input** (Tab / type number; L/A; W/H; R) | **partial** | polar + `#dynamic-input`. Add angle/length increments + Tab. |
| **Snap glyphs** per type + tooltip + **toggle (modifier)** + **global snap settings** | **partial** | `snapTarget` marker; add glyphs + `grid-snaps`. |
| **Auto-constraints** (Persistent relationships): snap→Coincident; H/V; snapped center→Concentric; …; glyphs; toggle | **missing** | `K.Constraints.add` + `TYPES`; infer from snap type + geometry; one undo. |
| **Selection**: window/crossing; Tab cycle; right-click (Delete, Construction toggle, Properties, Done/Cancel) | **partial** | `selectAt`, `enclosingBoundary`, `showContextMenu`; window/crossing partly; construction toggle new. |
| **Construction geometry**: any entity toggled; dashed; **ignored for profiles** | **missing in part sketch** | add `construction` flag; **`extract_profiles` skip**; render dashed. |
| **1 drawing command = 1 undo step** | **exists** | `doc.transaction`. |
| Tests: snaps on non-XY plane; auto-constraints; exact lengths | **to add** | `tests/part-sketch*`, `constraints`. |

### Phase 3 — constraints, dimensions, project geometry

| Inventor item | Status | Cheapest |
|---|---|---|
| **Geometric constraints** + glyphs + constraint list: Coincident,Collinear,Concentric,Fix,Parallel,Perpendicular,Horizontal,Vertical,Tangent,Smooth(G2),Symmetric,Equal | **partial** | `TYPES` has all but **Smooth**; add `Smooth` if feasible (kernel G2 not needed; solver residual). `constraint-manage`, glyphs. |
| **General Dimension `D`**: type from selection (line→length,2pt→distance,2lines→angle,circle→diameter,arc→radius); click place text; type value Enter | **missing (single command)** | `constraint-add` chooses type manually; add `D` inferring type from selection; reuse `DIMENSIONAL`. |
| **Driving** default; **driven (reference)** checkbox | **missing** | add `driving:false` (InventCraft `driving`); reference dims **excluded from solve**, update after solve. |
| **Parameters/expressions** `d0=25mm`, `d1=d0*2` | **exists** | `K.Expressions`, `PartDocument`, `hoist_dimensions`, `dN`. (`d0`-style naming vs current `d1`; fine.) |
| **Sketch status** "Fully constrained"/"Under-constrained: N DOF"; color full vs under; configurable | **partial** | `constraintReport`; `constraint-solve` shows; **no DOF coloring**; add status bar + color. InventCraft `_analyse_freedom` idea. |
| **Drag with solver**; preserve constraints; **over-constraining/conflict rejected before commit** + warning | **partial** | `enforce` inside `transaction` rolls back; part-sketch **not drag-wired**; add part-sketch drag + pre-check `solve(apply:false)`. |
| **Project Geometry**: edges/vertices/origin/axes/silhouette; linked; distinct color; **Project Cut Edges** | **partial** | `sketch.projected`, `projected_geometry`, `kernel.section`, `kernel.extract-curves`, `N.read_shape`; **projected not in profile extraction**; **no `stale`**; **projected not snappable currently**; need link + color + construction. `kernel.project_to_plane`(InventCraft). |
| **Auto-project origin**; origin+axes always visible/snappable | **missing** | sketch origin + axes; snap `origin`. |
| Glyph toggle; show all; delete constraint from glyph | **partial** | `constraint-hints`, `constraint-clear`, manager; delete-from-glyph new. |
| Tests: solver per type; rectangle 4 dims+1 pos fully; conflict rejected; param change updates; project follows source | **partial** | `tests/constraints*`, `part-sketches`, `spatial`; add part-sketch + project tests. |

### Phase 4 — profiles + features

| Inventor item | Status | Cheapest |
|---|---|---|
| **Profile detection**: closed loops, nested holes, **regions between crossing lines**; hover highlight; click select; construction+reference ignored | **partial** | §6. `extract_profiles` (nested, no crossing); `enclosingBoundary` (crossing, browser); **InventCraft `sketch_regions_faces` PORT**; construction skip; profile hover new. |
| **Extrude** panel: multi-profile; distance; direction one/both/symmetric/two-dist; **Join/Cut/Intersect/New Solid**; taper; **extents Distance/To Next/Through All**; **live preview** | **partial** | `PART EXTRUDE` + docked `command-panel` live preview + `scratch.request`; `operation` exists; `cq.Solid.extrudeLinear` taper; **no both-sides/symmetric/two-dist; no to-next/through-all; no profile multi-select region**. InventCraft extents ideas. |
| **Revolve**: sketch line or origin axis; full/angle | **partial** | `PART REVOLVE`, `cq.Solid.revolve`, angle 0.01..360; axis from vector; **axis-from-sketch-line not wired**; origin axis = revolve axis. |
| **Hole/Fillet/Chamfer/Shell/Pattern/Mirror** same selection + feature history; only adapt existing | **exists/partial** | `part-hole/fillet/chamfer/shell/pattern/mirror`, `resolve_refs`, `operation`, `modify`. Hole from sketch POINT; **not yet sketch-on-face + hole placement on face**. |
| **Sketch-feature link**: edit sketch recomputes dependents in **one undo**; broken profile → **error, not silent delete** | **partial** | `hoist_dimensions`, chained-hash rebuild, `profiles_for`, `status:'error'`; `partSnapshot` + `doc.transaction`; **note §7 undo dual-stack**; profile-missing already yields `status:'error'` + message, need explicit message + UI. |
| **Sketch on face**: planar face like origin; body changes → follow if identifiable else warn; document limitation | **partial** | `plane.type=='face'`, `plane_frame`, `resolve_refs`; **JS can't solve; not planar-checked; `explicitPlane` throws; limitation = no persistent naming; doc honestly.** |
| **Work features** optional: plane offset/angle/3-pt/midplane/tangent; axis through edge/2pt/cylinder; point; usable as sketch planes | **partial** | `workplane`/`workaxis` feature types + `workplanes`; basic explicit work plane; **constructions listed in §3; not all kinds; no work point.** |
| Tests: profile rect/hole/overlapping circles + extrude; edit→recompute; undo/redo; round trip; STEP | **partial** | `tests/part-*`, `kernel.test.py`, `native-curves`, `part-model`; **add region tests + round trip.** |

---

## 6. Profile detection (closed regions, holes, crossing lines)

**Goal**: from sketch entities (excluding **construction** + **reference/
projected**), find **smallest enclosed regions**, **nested holes**, **regions
formed by crossing lines**, with hover + select; output exact OCCT-compatible
wires.

**Current KestrelCAD `tools/part_sketch.py extract_profiles`** (part profiles):
- flatten entities → 2D segments on plane (`entity_segments`; `POINT` ignored;
  `ARC`→bulged segment; full arc→circle; `CIRCLE`→own loop; **bulged
  polylines**); snap endpoints `key` quantum **1e-5**, match **1e-4**;
- **rejects** open profiles, **branching** (>2 connections), **self-
  intersecting** loops, zero-length; circles + chains; 
- **nesting**: parent = smallest strictly larger containing loop
  (`point_in_loop`, centroid test); `depth`; **even depth = profile, odd =
  hole**; holes = direct odd children; `area` minus holes; **sorted by area
  desc + canonical**; `wire_definition` → `N.wire`;
- **does NOT**: split at intersections, form regions from **crossing lines**,
  skip **construction**, include **`projected`**, or detect hover regions.
- (`docs/PART-MODELING-PLAN.md`: "no nested-loop/self-intersection extractor"
  is stale; nested exists; crossing + construction missing.)

**Current KestrelCAD browser `app.js enclosingBoundary`** (hatch region,
**not** part profiles): tessellate `LINE/POLYLINE/CIRCLE/ARC/ELLIPSE/SPLINE`;
edge graph; **bridge open ends** (gap tol); **split edges at intersections**;
**smallest closed region containing point**; nesting; `allowEdge`. **No
construction skip, no part-sketch reuse, no hole extraction as profiles.**

**Current native `K.Kernel.profile`**: caller supplies closed entity; no
region detection. `kernel-ui` `plane-surface` first profile + holes.

**InventCraft `datum/core/kernel.py sketch_regions_faces`** (**best**, §8):
**real planar decomposition**; build OCCT edges from sketch entities (**skip
`construction`**); `_split_at_intersections`; `_bounding_only` (drop non-
bounding); **host sheet face** split with `BRepAlgoAPI_Splitter`
(`SetFuzzyValue(1e-7)`, parallel); drop border-touching + tiny (`<1e-9`)
faces; `_whole_edges`; **deterministic order (area, centre)**; **overlapping
circles → N regions**; `ProfileSelection (sketch_id, center_u, center_v)`;
`resolve_profile` matches region centres + merges touching; `Sketch.
project_geometry` `stale`.

**Recommended algorithm (Phase 4)** — **two tiers**, kernel optional:
1. **Browser (no kernel)**: port/extend `enclosingBoundary` to sketch local 2D,
   **skip construction + projected-reference-for-profile**, output ordered
   loop(s) + nested holes + **crossing splitting**; keep current
   `extract_profiles` semantics for simple closed loops; **hover highlight +
   click select**. Bounded.
2. **Kernel (authoritative, when available)**: **PORT** `sketch_regions_faces`
   into `tools/part_sketch.py`/`tools/part_features.py` (OCP `BRepAlgoAPI_
   Splitter`, construction skip, deterministic order); `extract_profiles` as
   fallback; **reject invalid before commit** (`N.checked`).
- Keep `extract_profiles` nesting + hole rules; add **regions-from-crossing**
  + **construction** + **`stale`/`projected` reference-only** + **stable
  profile id** = `{sketch, profile}` + optional `center_u/center_v` anchor
  (InventCraft `ProfileSelection`) + `region` key for crossing-region re-id.

---

## 7. Data model proposal (inside existing feature history + `.kcad`, optional additions)

**No format bump.** Keep `.kcad` `format:'kestrel-cad'`, **v3 written; v1/v2
load** (`model.js validate` accepts `[1,2,3]`); **`part.version=1`**;
**all new fields optional**; unknown/missing tolerated; `Python
validate_sketches` + `PartDocument.validate` stay permissive. Hard rule 5.

### 7.1 Origin (per part, optional)

```json
"part": {
  "version": 1,
  "origin": {
    "visible": true,
    "planes": { "xy": true, "xz": true, "yz": true },
    "axes":   { "x": true, "y": true, "z": true },
    "center": true
  }
}
```
Synthesized geometry; **not** a feature; **not** added to feature history.
Default origin frame `{origin:[0,0,0], x:[1,0,0], y:[0,1,0], z:[0,0,1]}`.

### 7.2 Sketch record (extends existing `part.sketches[]`, all optional additions)

Current: `{id,name,plane,entities,constraints,projected}`. Proposed superset:

```json
{
  "id": "sk1", "name": "Sketch1",
  "plane": { "type": "xy" },
  "origin": { "origin": [0,0,0], "x": [1,0,0], "y": [0,1,0] },
  "visible": true, "suppressed": false,
  "constructionOnly": false,
  "grid": { "visible": true, "spacing": 10, "snap": true },
  "entities": [ { "id": "e1", "type": "LINE", "points": [[0,0,0],[40,0,0]], "construction": false, "reference": false, "layer": "0" } ],
  "constraints": [ { "id":"c1","type":"distance","a":{"entity":"e1","point":"start"},"b":{"entity":"e1","point":"end"},"value":"d1","driving":true,"suppressed":false } ],
  "dimensions": [ /* optional explicit list; currently dimensional constraints are inline + hoisted to part.parameters */ ],
  "parameters": [ { "name":"d1","expression":"25 mm" } ],
  "solverState": { "status":"under-constrained","degreesOfFreedom":1,"rank":3,"equations":4,"variables":4,"redundantEquations":0,"converged":true,"conflicts":[] },
  "projected": [ { "id":"p1","kind":"edge","body":"Body1","edge":{"id":"e-…","fingerprint":{}},"construction":true,"stale":false } ],
  "profileRefs": [ { "sketch":"sk1","profile":0,"center":[20,10],"holes":[1] } ]
}
```

### 7.3 Plane reference (superset of current `plane`; reuse `P.frame` + Python `plane_frame`)

```json
"plane": {
  "type": "xy | xz | yz | workplane | face | explicit",
  "origin": [0,0,0], "x": [1,0,0], "y": [0,1,0],
  "name": "XY",
  "ref": { "id": "f-…", "fingerprint": {}, "owner": "f1", "roles": [], "index": 0 },
  "body": "Body1",
  "reversed": false
}
```
- `xy/xz/yz`: `part-sketches.PLANES` + `tools/part_sketch.ORIGIN_PLANES`.
- `workplane`/`explicit`: explicit frame (currently **JS `explicitPlane`
  rejects `type:'workplane'`; use `origin+x+y`, or normalize**).
- `face`: `body` + `face` ref (`{id,fingerprint,index}`); **Python
  `plane_frame` resolves at rebuild; facing-camera `reversed`; planar-only;
  `stale`/error if `resolve_refs` can't match; limitation = no persistent
  naming.**
- `workplane`/`workaxis` referenced by **feature id** name (InventCraft
  `plane_ref`, §8).

### 7.4 Work features (reuse `PartDocument.TYPES`, optional, **after** core phases)

```json
{ "id":"wp1","type":"workplane","name":"Work Plane1","params":{
   "kind":"offset|at_angle|three_point|midplane|tangent|explicit",
   "plane": {…}, "offset":"10","angle":"45","points":[[…],[…],[…]],
   "ref": {…}, "x":[…],"y":[…],"origin":[…] } }
{ "id":"wa1","type":"workaxis",  "name":"Work Axis1", "params":{
   "kind":"edge|two_points|cylinder|intersection","refs":[{…}], "direction":[…], "origin":[…] } }
{ "id":"wp1","type":"workpoint","name":"Work Point1","params":{ … } }
```
Currently `workplane` stores `{plane}` / explicit `{origin,x,y}`; `workaxis`
stores axis; **no `workpoint` type** (`PartDocument.TYPES`). Construction; no
solid. (`docs/FEATURE-HISTORY.md`.)

### 7.5 Feature link (unchanged shape; profile reference optional)

```json
{ "id":"f1","type":"extrude","name":"Extrude1","suppressed":false,
  "params":{ "sketch":"sk1","profile":0,"operation":"new|join|cut|intersect",
    "distance":"d1","vector":[0,0,10],"taper":0,"holes":[…] } }
```
- `profile` index (current) **or** `profileRef {sketch,profile,center}`.
- `params.sketch`, `params.profile`, `params.holes`, `params.operation`,
  `params.target`, face/edge `{id,fingerprint,index}`; expression strings.
- **Sketch-feature link**: editing sketch → rebuild dependents; chained-hash
  invalidation already includes `_sketch`; **one undo**; broken profile →
  `status:'error'`, clear message, **not silently deleted**.
- **`projected`** reference kinds `edge|face`, `body`, `id`, `fingerprint`,
  `index`, `construction`, `stale`; `kernel.section`/`extract-curves` for
  project-cut-edges; **must be `reference` (not profile geometry)**.

### 7.6 Undo atomicity (current + caution)

- **Drawing**: `doc.transaction(label,fn)` snapshot; `Constraints.enforce` +
  `SpatialConstraints.enforce`; `Production.associations` + `Fields.refresh`;
  `validateProject`; **rollback**; `before===after` no-op; **1 user action =
  1 undo**; `K.Constraints.removeReferences`; undo 80 + 32MB.
- **Part**: `partSnapshot()` (separate `partHistory`, ≤32) **and**
  `doc.transaction('Rebuild part'…)`. `PART UNDO/REDO` vs global `undo/redo`.
  **One sketch edit should = one undo step**; need ensure **not double-counted**
  across the two stacks; **recompute validated before commit** (hard rule 8;
  `K.Kernel.operate` pattern: validate all outputs before `doc.transaction`;
  `doc.revision` staleness). **Invalid kernel results rejected before
  committing undoable change**; per-feature `status:'error'` inside a
  successful rebuild is reported, **but** `partRebuild` currently commits
  other bodies; decide policy in Phase 4 (docs say invalid rejected before
  `doc.transaction`, per-feature error reported). **No new undo for preview**
  (`previewOnly`).
- **One sketch edit = one undo step, not per mouse move** (hard rule 5); drag
  commits once on release inside one `transaction`; InventCraft
  `push_sketch_steps`/`push_undo` dedupe + Finish-Sketch compression idea.

### 7.7 Kernel availability (hard rule 4)

- `GET /api/capabilities` `brep`/`partRebuild` = CadQuery present; `tools/
  serve.py` localhost-only. `K.Kernel.request` **requires
  `location.hostname∈{127.0.0.1,localhost}`** → **file:// standalone can't
  create solids**; `partRebuild` `POST /api/part/rebuild`. `part_worker`
  `ImportError` → clear message. **Sketching + constraints work offline**
  (browser solver); **only solids need kernel** + **clear message**. Currently
  `partRebuild` attempts POST and surfaces `Local part rebuild failed…`;
  `docs/FEATURE-HISTORY` says no rebuild attempted without kernel + cached
  mesh; **add explicit `kernel unavailable` check** (Phase 5.6). **Cached
  native body + display mesh stays viewable; `.kcad` round trip; `meshHash`.**
- `part_worker` bounded subprocess; `K.Kernel` `doc.revision`; `N.checked`.
- **Offline standalone `Kestrel-CAD.html`** (`tools/build.py`, no CDN); build
  ignores `inventcraft`. (hard rules 3,4,7.)

---

## 8. InventCraft study (`./inventcraft`, MIT)

### 8.1 What it is + license

- `inventcraft/` = copy of **InventCraft**, package **`datum`**, app name
  **DATUM** ("InventCraft, formerly DATUM"; `datum/__init__.py`); **MIT
  License, Copyright (c) 2026 SIA IITEG** (`inventcraft/LICENSE`).
  `docs/INVENTCRAFT-ANALYSIS.md` notes local repo `OlegUshakov-pl/inventcraft`
  fork of **`Artis-98/inventcraft`**; **TASK-3 rule 7** says source
  `Artis-98/inventcraft` + header `Adapted from Artis-98/inventcraft (MIT)`.
  Existing KestrelCAD already credits `https://github.com/Artis-98/inventcraft`
  in `THIRD-PARTY-NOTICES.md`.
- **Rule 7 compliance**: treat `inventcraft/` **read-only**; never modify;
  never import at runtime; `tools/build.py` + `tools/verify.py` + test runner
  **already ignore it**; **no nested `.git`** found; copying allowed (MIT)
  **only own `datum/` source**, with `Adapted from Artis-98/inventcraft (MIT)`
  header + `THIRD-PARTY-NOTICES.md` (project, repo link, copyright, **full
  MIT text** from `inventcraft/LICENSE`, list of adapted KestrelCAD files).
  **Existing precedent**: `tools/part_features.py` header "Sweep/loft ideas
  adapted from InventCraft (MIT, Copyright (c) 2026 SIA IITEG) …
  `datum/core/kernel.py` `sweep_h`/`loft_h`, `datum/core/features.py`
  `SweepFeature`/`LoftFeature`. Re-implemented…" + `THIRD-PARTY-NOTICES.md`.
  **Naming**: TASK says `THIRD_PARTY_NOTICES.md`; actual file is
  **`THIRD-PARTY-NOTICES.md`** (update that file).
- **Other licenses / third-party in InventCraft**: PySide6/Qt **LGPL-3.0**,
  OpenCASCADE `cadquery-ocp` **LGPL-2.1 + OCCT exception**, VTK **BSD-3**
  (transitive), **NumPy BSD-3**, `cryptography` Apache/BSD, MCP **MIT**,
  Python PSF (`inventcraft/THIRD-PARTY-NOTICES.md`). **Do not port** GUI
  (PySide6) or NumPy dependency (browser has no NumPy; KestrelCAD already has
  OpenCascade; KestrelCAD solver is own JS). **`datum/stdlib/**` NOT under
  MIT** — fastener/profile CSVs from **FreeCAD Fasteners LGPL-2.1-or-later**,
  **FreeCAD BIM LGPL-2.1-or-later**, **cq_warehouse Apache-2.0**
  (`datum/stdlib/LICENSES/`). **SKIP.** No per-file license headers; no
  nested `.git`. **Desktop GUI app** — port **algorithms + data model**, not
  GUI (`datum/ui/**`, `datum/app.py`, `datum/mcp/**` SKIP). No commercial CAD
  code; "Autodesk/Inventor referred to only to describe DATUM".
- **Stack**: raw `OCP` (cadquery-ocp OCCT 7.9), Python 3.14, NumPy; KestrelCAD
  = CadQuery 2.8.0 + OCP, Python 3.10+ lazy OCP imports, **own JS solver**,
  plain JS + Canvas/WebGPU. **`docs/INVENTCRAFT-ANALYSIS.md`** already exists
  (Phase-0 for TASK-2); TASK-3 should **not** rewrite it; add any new
  attribution to `THIRD-PARTY-NOTICES.md`.

### 8.2 Sketching study + classification (PORT / IDEA ONLY / SKIP)

Classification per TASK-3 rule 8. KestrelCAD counterpart noted; "better?"
= better than current KestrelCAD. **PORT** = copy/adapt MIT code (attribution);
**IDEA ONLY** = re-implement in KestrelCAD's own way; **SKIP**.

| InventCraft piece | Class | Better than KestrelCAD? | Target in KestrelCAD | Why |
|---|---|---|---|---|
| **Sketch plane selection UI** `ui/main_window.py new_sketch` `show_plane_picker(document.planes,…)`, `STANDARD_PLANES`, `set_pick_mode("face")`, `_pending_plane_pick`, `_draw_visible_planes`, `Esc` cancel, status "Pick a plane…origin planes shown…flat face…not flat" | **IDEA ONLY** | partly (KestrelCAD partial plane dropdown; no picker highlight; no planar check) | **browser JS** | **Do not port Qt GUI.** Reuse KestrelCAD `hit`/`partSelectedRef`, `U`, `showContextMenu`, `renderer`. `SKIP` the Qt viewport. |
| **`plane_from_face`** + **`reversed_plane`** + **`eye_side`** (sketch on flat face **facing camera**, remembers through rebuilds; reject non-planar) | **IDEA ONLY** (+ small **PORT** of `plane_from_face` math if copied) | yes for planar-check + camera-facing | **browser JS** + **kernel `plane_frame`** | KestrelCAD `plane_frame` exists in Python; need JS check `faces[].type=='PLANE'` + `K.Math.basis`, and expose normal. |
| **`SketchPlane`** `{origin, normal, xdir, name}`; `to_2d/to_3d`; `STANDARD_PLANES`; `plane_ref` (by name; moves with work plane) | **IDEA ONLY** | partly | **browser JS** + JSON | KestrelCAD `{origin,x,y}` frame + `P.frame`; `plane_ref` add. |
| **`RefSet` / `naming.ShapeRef`** persistent topology refs (kind,index,centre,size,geom,local,roles,adjacent,via,fell_back; `capture_from`, `resolve`, `rebind`, `RefSet`, role-first→fingerprint→index; `POSITION_TOLERANCE=5`,`SIZE_TOLERANCE=.35`) `core/naming.py` | **IDEA ONLY** (already done) | not better | **tools/ Python** + JSON | KestrelCAD has equivalent `face/edge_fingerprint`, `assign_ids`, `best_match`, `resolve_refs`, `owner/roles`. **SKIP code**; document equivalence. |
| **Sketch entity model** `core/sketch.py`: `SketchPoint`(origin/fixed/…), `SketchLine`, `SketchCircle`, `SketchArc`, `SketchEllipse`, `SketchSpline`, `SketchText`, **`construction`**, `Projection`(source,entities,**construction**,**stale**), `ensure_origin_point`, `_read_driven`, `dimension_scope`, drag `anchors` + `DRAG_WEIGHT`, rebuild pruning | **IDEA ONLY** | partly (construction, stale, grounded origin, text-profile, driven) | **browser JS** + JSON | KestrelCAD part sketch is `POINT/LINE/POLYLINE/CIRCLE/ARC`. Harvest **`construction`, `stale`, `ensure_origin_point`, `driving`, drag anchors**; SKIP porting whole model. |
| **Constraint solver** `core/sketch.py` + `core/lstsq.py`: LM damped least squares, **numeric Jacobian**, NumPy `solve`+`pinv`, **step limiting**, **SVD rank → DOF** (rel 1e-6), **`_analyse_freedom` null-space → free_points/free_radii/free_motion/free_turn**, `solve_message`, `_find_conflicts`, keep-radii-positive, `max_iter`, **two-pass drag** | **SKIP** (solver) + **IDEA ONLY** (`_analyse_freedom`, two-pass drag, `_find_conflicts`, `distance_pl`,`ground`,`radial_gap`,`offset`,`driving`,`flip`,`distance_x/y` naming) | **KestrelCAD own JS solver is better integrated; no NumPy; slightly richer DOF already** | **browser JS** | `docs/INVENTCRAFT-ANALYSIS.md` says SKIP. KestrelCAD `constraints.js` LM + `rank` + `conflicts` + normalization + atomic rollback. **`_analyse_freedom` coloring** + **driven** are real gaps to re-implement. |
| **24 constraint kinds** `CONSTRAINT_KINDS` (+`DIMENSION_KINDS`) | **IDEA ONLY** | overlaps; KestrelCAD 21 + `suppressed` + `fix-entity`; InventCraft adds `distance_pl`,`ground`,`radial_gap`,`offset`,`point_on`,`fix`,`collinear`,`concentric`,`midpoint`,`symmetric`,`equal`,`distance_x/y` | **browser JS** | KestrelCAD `distance-x/y`,`point-on-*`,`midpoint`,`fixed`,`fix-entity`. Add selectively (`Smooth` in Phase 3; others optional). |
| **Dimension handling**: `value`,`expression`,**`name` `dN`**, **`driving`** (driven!), `label_offset`, `comment`, `flip`, `assign_names` `dN`, `dimension_scope`, `_read_driven`, `DIMENSION_KINDS`, `ModelParam`, `assign_names` every rebuild, `rewrite` on rename | **IDEA ONLY** (+ KestrelCAD already has `dN` hoisting + safe expr; **`driving` missing**) | partly | **browser JS** + `tools/` | Re-implement `driving`, `name`, optional `label_offset`, `flip`, `comment`. SKIP `eval` (InventCraft `params.py` uses `eval(...,{"__builtins__":{}})`; **KestrelCAD safe parser is better; hard rule no eval**). |
| **Profile / closed-loop detection** `kernel.sketch_regions_faces`, `_split_at_intersections`, `_bounding_only`, `_host_face`, `_touches_border`, `_whole_edges`, `_sketch_edge`, `sketch_path_wire`, `chain_wire`, `project_to_plane`, `ProfileSelection`, `resolve_profile`, `Sketch.project_geometry` | **PORT `sketch_regions_faces`** (+ `project_to_plane`, `chain_wire` ideas); **IDEA ONLY `ProfileSelection`** | **yes for crossing regions** | **tools/ Python (OCP)** + optional browser | KestrelCAD `extract_profiles` weaker; `enclosingBoundary` browser alternative. **Port `sketch_regions_faces`.** |
| **Sketch→feature flow** `SketchFeature`, `BuildContext`, `ctx.apply` join/cut/intersect/new, `resolve_profile`, `ProfileSelection`, `ExtrudeFeature`(extent/distance2/symmetric/asymmetric/through_all/to_plane/from_to/reversed/taper/thin/operation), `RevolveFeature`, `HoleFeature`, `Fillet/Chamfer/Shell`, `Pattern/Mirror`, `Sweep/Loft` | **IDEA ONLY** (+ already-**PORT** sweep/loft done in KestrelCAD `tools/part_features.py`) | partly | **tools/ + browser** | KestrelCAD `part_model.py` + `part-sketches`. **Extents** + **driven** + **construction** + **profile regions** are gaps. |
| **Project Geometry** `Sketch.project_geometry`, `Projection`(`stale`), `kernel.project_to_plane`, `_reference_snap_points` (snap + auto-project on pick, "as Inventor projects what a sketch is drawn onto"), `kernel.section`/`extract-curves` cut edges | **IDEA ONLY** (+ `project_to_plane` **PORT**) | partly (KestrelCAD has `projected` + `projected_geometry` but not linked-to-profile/snappable/stale) | **browser + tools/** | KestrelCAD `sketch.projected`, `projected_geometry`, `kernel.section`, `extract-curves`. |
| **Snaps / inference** `datum/ui/sketcher.py`: `SNAP_PIXELS=10`,`AXIS_SNAP_DEG=2.5`, grid (drawn==snapped), `_degree` (origin +3, fixed +1, junction bias), `_model_snap_points` (model corners + straight-edge midpoints flattened to plane, `MODEL_SNAP_LIMIT=20000`, `flat_length` filter, `is_seam` filter), `_reference_snap_points`, `_take_model_snap`→auto-project, `kernel.project_to_plane`, ortho/alignment, midpoint, `snap_grid`, `_snap_info`, `enter_plane_mode` | **IDEA ONLY** (not portable GUI) | partly | **browser JS** | KestrelCAD `snapPoint` + `geometry.snaps` + `SpatialIndex`. Add types/inference. **SKIP Qt drawing.** |
| **Model browser / tree** `datum/ui/browser.py`, `main_window` `_draw_visible_planes`, `browserExpanded`, `RefSet`, feature tree, `rollback`, `suppressed`, rename-rewrite refs, visibility | **IDEA ONLY** (**SKIP GUI**) | partly (KestrelCAD already has `renderBrowserTree`, `FEATURE_KIND`, `partHistory`, `rollbackIndex`) | **browser JS** | Reuse KestrelCAD; add **Origin** + construction + `stale`. **No Qt.** |
| **Undo** `document.snapshot`/`push_undo` dedupe, `note_change`, `push_sketch_steps` (**one step at Finish Sketch**, drag compressed), `UNDO_DEPTH=200`, `KEEP_RESULTS`, one-step `build()` | **IDEA ONLY** | partly | **browser JS** | KestrelCAD `transaction`, `partSnapshot`; harvest **sketch-step compression** + **Finish-Sketch** + **preview-not-committed**. |
| **Feature rebuild cache** chained `_definition`, `_built`, `bodycache`, `KEEP_RESULTS`, failure containment `feature.error`, `rebuild on last good body`, `unify` volume-check | **IDEA ONLY (already done)** | not better | **tools/** | KestrelCAD `StateCache`, chained hash incl `_sketch`, `unify`, `status:'error'`. |
| `datum/stdlib/**`, `datum/templates`, `datum/mcp`, `datum/ui`, `datum/bridge` (GUI/agent), `sheetmetal`,`cam*`,`frames`,`piping`,`beams`,`fastener*`,`threads`,`bom`,`explode`,`materials`,`requirements`,`provenance` extra, `drawing`,`views`,`hlr`,`dxf`,`sheet`,`assembly*`,`rules`,`fileformat` ZIP, `sheetmetal`, `CodeFeature` | **SKIP** | no | — | Out of scope / Drawing rule / assembly TASK-2 / no ZIP / no MCP / no GUI / no new licenses. |
| **`core/trim.py`, `core/features` trim helpers, `Geo` 2D** | **IDEA ONLY** | no | **browser JS** | KestrelCAD `Geo.offset`, `app.trim`, `src/trim*`, `geometry`. **SKIP.** |

**Where ported code should live**: **browser JS** for snapping/inference,
constraint model + solver, construction, dimension `driving`, view/picking,
model browser, profile picking, undo composition, plane `plane_from_face`
checks (needs kernel-exposed normal); **`tools/` Python** for **`sketch_regions_
faces`**, `project_to_plane`, `chain_wire`, `plane_frame`, `extract_profiles`,
exact OCCT wire building, `resolve_refs`, kernel ops — because they need OCP
and must stay **optional + bounded + no eval**; **never** import from
`inventcraft/`. 

### 8.3 Bottom line vs KestrelCAD

KestrelCAD **already** has an original (not InventCraft-derived) **2D LM
solver with DOF + safe expressions + `dN` + atomic rollback**, **part feature
history + `workplane`/`workaxis` + fingerprints + cache + sweep/loft
(PORT'd)**, **Drawing workspace untouched**, **native OCCT bodies**, **kcad
v3 + v1/v2**. InventCraft is **not** a better solver to port; **harvest
specific ideas** (`driving`, `_analyse_freedom`, `distance_pl`, `ground`,
`radial_gap`, `offset`, `construction`, `stale`, `ensure_origin_point`,
`reversed_plane`/`eye_side`, `plane_ref`, **`sketch_regions_faces`**,
`project_to_plane`, `ProfileSelection`, extrude **extents**, two-pass drag)
and **re-implement in KestrelCAD's own way**. The **one strong PORT** for
TASK-3 Phase 4 is **`sketch_regions_faces`**.

---

## 9. Risks, open questions, ordered implementation plan

### 9.1 Risks

1. **Drawing workspace coupling (hard rule 1).** Constraints + `enclosingBoundary`
   + `geometry.snaps` are shared with Drawing; part sketch reuses them via a
   **temporary `K.Drawing`** (`solveSketch`). Changing `TYPES`, `snapPoint`,
   or `geometry` risks breaking dimensions/tolerances/hatches/DXF. **Mitigate:
   additive only; part-sketch separate module; run `tests/constraints*`,
   `manufacturing`, `hatch*`, `exchange*`, `fields*`.**
2. **XZ origin normal discrepancy (see §9.2).**
3. **`explicitPlane` vs `plane_frame` split.** JS can't solve `workplane`/
   `face`; `part-sketch-ui` offers `workplane`/`face`. **Normalize plane in
   JS or add `/api/kernel` `plane-frame`; `explicitPlane` must not throw for
   `type:'workplane'`.**
4. **No persistent topological naming.** Face/edge refs are fingerprints +
   heuristic rebind; rename/reorder/resize can lose refs → `status:'error'`.
   **Document; don't promise; reject before commit.** TASK-3 out-of-scope.
5. **Sketch-on-face correctness.** `plane_frame` uses `face.Center()` +
   `normalAt()` + first-edge tangent; **no explicit `geomType()=='PLANE'`
   check**; `normalAt` orientation; degenerate face; face-center vs sketch
   origin choice; `reversed`. **Mitigate + warn; document limitation.**
6. **Profile robustness.** Current `extract_profiles` rejects crossing/self-
   intersecting; OCCT `BRepAlgoAPI_Splitter` port needs tolerance + fallback;
   hole nesting + `stale`/`construction`/`projected` rules; **reject invalid
   before commit.**
7. **Undo dual-stack (§7.6).** `partHistory` + `doc.undoStack`; one sketch
   edit must be **one** undo step; no per-mouse-move; preview not committed;
   `doc.revision`. **Test `JSON.stringify([undoStack,redoStack])`.**
8. **Offline / optional kernel (hard rule 4 + Phase 5.6).** file:// + no
   server can't create solids; sketching must work; **clear `kernel
   unavailable`**; cached mesh viewable; `/api/capabilities`. Currently
   `partRebuild` always tries; `K.Kernel.request` hostname check.
9. **Constraint edge cases.** Over-constraining/conflicting; redundant;
   `failed-to-converge` not proof; **reject before commit**; `Smooth`/G2;
   `driven` exclusion; `angle` branch; `ARC` angle handling; unit scaling
   (`P.MM`); `fix-entity` on `ARC` angles not scaled (`convertUnits`).
10. **Performance.** numeric Jacobian O(n·m); ≤160 vars; `SpatialIndex`;
    `enclosingBoundary` ≤3000 edges; OCCT splitter parallel; **hover region
    recompute debounce.**
11. **"One phase at a time" + hard rules.** small steps; verify before/after
    each phase; **compare 1754 baseline**; restore generated artifacts;
    `.kcad` v1/v2; `fingerprint` excludes `inventcraft`/`docs`; **don't
    modify `inventcraft`.**
12. **Terminology drift.** task `.kcad v2` vs actual **v3**; `XC`/`XZ`;
    `THIRD_PARTY_NOTICES.md` vs actual **`THIRD-PARTY-NOTICES.md`**;
    `Artis-98/inventcraft` vs local `OlegUshakov-pl/inventcraft` fork;
    `Parametric`→`SKETCH`; Model `SOLID/PART/...` not legacy names; "24
    constraints" vs actual **21**. **Use actual code names.**

### 9.2 Open questions (need user confirmation before Phase 1)

1. **XZ normal.** TASK-3 Phase 1 test says **"XZ normal Y"**, but KestrelCAD
   currently uses **`xz` frame x=[1,0,0], y=[0,0,1] → normal = −Y** in
   `part-sketches.PLANES`, `part-sketch-ui.ORIGIN`, `tools/part_sketch.
   ORIGIN_PLANES`, `P.frame`, Python `plane_frame`. **Confirm: keep existing
   `xz` = −Y for back-compat, or make *new* origin-XZ normal +Y while leaving
   existing `xz` sketches unchanged?** (Existing `.kcad` `xz` relies on −Y.)
   And confirm spelling **`xz`** (not `XC`).
2. **Origin XZ plane name/normal** for the new Origin folder vs existing
   `xz`.
3. **Undo stack policy** for part sketches (§7.6): merge `partHistory` with
   `doc.transaction`, or keep separate `PART UNDO`? TASK says one user action
   = one undo step globally.
4. **Kernel-unavailable behavior** exact message + whether to check
   `/api/capabilities` before rebuild (Phase 4.4 + 5.6).
5. **Sketch mode container:** in-viewport (not modal) confirmed; **"dimmed/
   non-pickable"** scope; projected exception.
6. **Construction** representation confirmed (`construction` flag).
7. **`workpoint`** type name + which work-plane/axis constructions in scope
   (Phase 4.7 optional).
8. **Projected reference** source stability + `stale` handling.
9. **Profile representation** `{sketch,profile}` + optional `center_u/v` vs
   region key for crossing regions.
10. **`Smooth`** + **driven** scope.
11. **InventCraft attribution** file naming `THIRD-PARTY-NOTICES.md`, header
    `Adapted from Artis-98/inventcraft (MIT)`, source link; which exact
    functions PORT (`sketch_regions_faces`, `project_to_plane`, …).
12. **`enclosingBoundary` reuse** vs OCCT-only region detection (browser
    offline path).

### 9.3 Ordered implementation plan (small, independently testable; reuse existing; verify each)

Each step: stop → report → wait; `verify.py` before/after; minimal diffs; new
JS in own modules; new Python under `tools/`; tests skip if CadQuery missing;
never touch `inventcraft/` or Drawing behavior.

**Foundation (no kernel regressions):**
0. Keep baseline **1754/0/90**; restore generated artifacts; docs only here.
1. **Origin model** (pure JS + JSON optional): `Origin` synth + visibility;
   `K.Math.basis`/`P.frame`; origin-plane transforms test (**resolve §9.2.1
   XZ**); no solid. 
2. **Plane reference normalize**: `explicitPlane` accept `workplane`/`explicit`
   + explicit frame; `plane` superset; **planar check**; `reversed`; **JS↔
   Python parity test** (`plane_frame`).
3. **Sketch object/mode** (separate Model-workspace mode, **not** Drawing):
   create sketch on origin/work/face; **one undo**; persist optional fields;
   **no viewport edit yet**.
4. **Camera `setViewToPlane(frame)`** + **animate** + `Look At` + ViewCube +
   F6; remember/restore; origin/axes + **grid**; test no undo change.
5. **Model browser**: Origin + Sketches + Features + Work features; eye;
   context menu; double-click edit; reuse `renderBrowserTree`.
**Sketch drawing (browser, offline):**
6. **Part-sketch viewport editor** + contextual **Sketch** tab + Finish
   Sketch; reuse 2D `Geo`; **one undo per command**; ESC.
7. **Snaps on plane** (local 2D ↔ world): ray∩plane; endpoint/midpoint/center/
   intersection/nearest/perpendicular/tangent/quadrant/**origin**; alignment;
   glyphs; toggle; settings; angle/length + **dynamic input + Tab**; **tests
   on non-XY plane**. Don't change Drawing `snapPoint`.
8. **Construction** flag + dashed + ignore; **`stale`** projected.
9. **Auto-constraints** + manual constraints in part sketch (`K.Constraints`);
   glyphs; toggle; reuse `enforce`; **conflict reject before commit**.
**Constraints/dimensions:**
10. **General Dimension `D`**; driving + **driven**; `Smooth`; status bar +
    **DOF coloring** (null-space idea); **drag-with-solver** part sketch;
    pre-check `solve(apply:false)`; `dN` reuse.
11. **Project Geometry** linked + `stale` + construction color; **Project Cut
    Edges** (`kernel.section`); auto-project origin; snap to projected.
**Profiles/features (kernel optional):**
12. **Construction/reference skip + crossing-region profiles**: browser
    `enclosingBoundary`-style + **PORT `sketch_regions_faces`**; **construction
    not a profile**; nested holes; stable `{sketch,profile,center}`; hover
    pick; reject invalid before commit. **Clear `kernel unavailable` for
    solids.**
13. **Extrude** Inventor panel: multi-profile; direction; operation; taper;
    **extents**; live preview; one undo; recompute dependents; **broken
    profile → error**. Revolve axis; then Hole/Fillet/Chamfer/Shell/Pattern/
    Mirror reuse.
14. **Sketch-feature link**: edit sketch → recompute in **one undo**; broken
    profile `status:'error'`; **nothing silently deleted**; round trip; STEP.
15. **Sketch on face**: planar check; `plane_ref`; `reversed`; follow-or-warn;
    **document topological-naming limitation**.
**Work features + polish (optional/Phase5):**
16. `workplane`/`workaxis`(+`workpoint`) constructions + kinds; usable as
    sketch planes; persisted.
17. Shortcuts (`docs/SKETCH-SHORTCUTS.md`; **`L C D E S Esc F6`**; no
    collision); right-click menu; Ctrl+K; `docs/SKETCH-WORKFLOW.md`;
    README; `verify.py --previews`; rebuild `Kestrel-CAD.html`; offline
    check + kernel-unavailable.
**InventCraft attribution:** add `Adapted from Artis-98/inventcraft (MIT)`
+ update `THIRD-PARTY-NOTICES.md` (full MIT © 2026 SIA IITEG + file list);
**no `datum/stdlib`.**

---

## 10. Key file references (actual code)

**KestrelCAD browser:** `src/constraints.js`, `src/constraints-ui.js`,
`src/spatial-constraints.js`, `src/spatial-ui.js`, `src/part-sketches.js`,
`src/part-sketch-ui.js`, `src/part-document.js`, `src/part-ui.js`,
`src/part-sketch-ui`, `src/model.js`, `src/production.js`, `src/math.js`,
`src/geometry.js`, `src/renderer.js`, `src/viewcube.js`, `src/app.js`
(`snapPoint`,`hit`,`partFaceAt`,`partNearestRef`,`enclosingBoundary`,
`transaction`,`cancel`,`dynamic-input`,`renderBrowserTree`,`partRebuild`,
`partSnapshot`), `src/kernel.js`, `src/kernel-ui.js`, `src/fusion-ui.js`,
`src/workspaces.js`, `src/ui.js`.
**KestrelCAD kernel/server:** `tools/part_sketch.py`, `tools/part_features.py`,
`tools/part_model.py`, `tools/part_worker.py`, `tools/kernel.py`,
`tools/serve.py`, `tools/part_worker`, `tools/build.py`, `tools/verify.py`,
`tools/quality.py`. **Persistence:** `model.js validate`, `part-document.js`,
`kcad` v1/2/3. **Docs:** `docs/PART-MODELING.md`, `docs/PART-MODELING-PLAN.md`,
`docs/FEATURE-HISTORY.md`, `docs/WORKSPACES.md`, `docs/INVENTCRAFT-ANALYSIS.md`,
`docs/VIEWCUBE.md`, `THIRD-PARTY-NOTICES.md`.
**InventCraft (read-only, MIT © SIA IITEG):** `inventcraft/LICENSE`,
`inventcraft/THIRD-PARTY-NOTICES.md`, `inventcraft/datum/core/sketch.py`,
`inventcraft/datum/core/lstsq.py`, `inventcraft/datum/core/kernel.py`
(`sketch_regions_faces`,`_split_at_intersections`,`_bounding_only`,`_host_face`,
`_touches_border`,`_whole_edges`,`_sketch_edge`,`project_to_plane`,`chain_wire`,
`sketch_path_wire`,`sweep_h`,`loft_h`,`plane_from_face`,`reversed_plane`,
`eye_side`,`STANDARD_PLANES`,`SketchPlane`), `inventcraft/datum/core/features.py`
(`SketchFeature`,`ExtrudeFeature`,`RevolveFeature`,`ProfileSelection`,
`resolve_profile`,`BuildContext`,`FEATURE_TYPES`), `inventcraft/datum/core/
naming.py`, `inventcraft/datum/core/provenance.py`, `inventcraft/datum/core/
document.py`, `inventcraft/datum/core/params.py`, `inventcraft/datum/core/
modelparams.py`, `inventcraft/datum/ui/sketcher.py`, `inventcraft/datum/ui/
main_window.py`, `inventcraft/datum/ui/browser.py`, `inventcraft/datum/stdlib/`.
