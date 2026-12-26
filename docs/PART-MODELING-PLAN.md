# Step 0 — Parametric part modeling: study and plan

Scope: add an InventCraft-style sketch → feature → editable feature-tree workflow **on top of** the current app. No drafting/dimension/DXF changes; UI stays English and Fusion-like; native OCCT/CadQuery only, through the existing local worker. This is a *plan*; no implementation yet.

## 1. Native solids today

`Drawing.serialize()` writes `{format:'kestrel-cad', version:2, production, name, units, currentLayer, layers, entities, camera}` (`web/src/model.js:150`); versions 1–2 load (`:20-21`). A native body is a normal `type:'MESH'` entity carrying an extra `solid` object (`web/src/kernel.js:12-21,22-28`): `provider:'OCCT'`, base64 BREP (≤16 MiB), 16-number transform, OCP version, `volume`, `area`, `solidCount`, `tolerance`, positional `edges`/`faces` tables, sampled `edgePolylines`, and `meshHash` (FNV of `JSON.stringify([vertices,faces])`, `web/src/kernel.js:6-11`). Display tessellation (`vertices`, `faces`) is stored independently of the BREP; `web/src/kernel.js:30-46` patches segment generation, composes transforms and re-hashes on moves; geometry cache is a WeakMap, not serialized (`web/src/model.js:124,146-149,173`). The deleted `docs/NATIVE-SOLIDS.md` (`git show 4048fa4:docs/NATIVE-SOLIDS.md`) confirms this split and that topology indices are current-shape only.

Creation/editing goes browser → `K.Native.request(op, inputs, params, tolerance)` (`src/kernel.js:60-65`) → POST `/api/kernel` (`tools/serve.py:126-128`) → `native_worker()` (`:208-256`, header/origin/size checks, 64 MiB limit, global lock, 60 s subprocess) → `tools/kernel.py` operation allowlist (`:19-23`). `pack()` (`kernel.py:168-197`) calls `shape.tessellate(tolerance,0.15)` and returns `{mesh,edges,faces,edgePolylines,volume,area,solidCount,valid:true}`; `pack_many()` (`:235-246`) returns `{bodies:[{...sourceIndex}]}`. There is **no** tessellation or part endpoint. Without localhost the UI keeps rendering the cached mesh but native operations fail with a clear message (`kernel.js:61`). STEP/IGES/BREP/STL export lives in `kernel.py:469-492` via `kernel-ui.js:103-104`; `src/exchange.js:593-603` only writes faceted 3DFACEs to DXF.

## 2. Sketch plane, solver, parameters

One sketch plane is stored as `drawing.production.parametric = {enabled, units, plane, parameters, constraints}` (`src/constraints.js:37-65`); `plane` is cloned from `production.ucs` and turned into a frame by `P.frame(ucs)` (`src/production.js:75-83`). The solver maps entities to local XY and rejects off-plane geometry (`constraints.js:69-75`); `Constraints.solve/enforce` (`:127-148`) runs inside every `Drawing.transaction()` (`model.js:153-172`). It supports LINE/POLYLINE/POINT/CIRCLE/ARC and 24 constraint types with a damped least-squares solver and hard limits (`:35,67-147`). `docs/PARAMETRIC.md` (deleted at `47cbabd`, recoverable with `git show 47cbabd^:docs/PARAMETRIC.md`) states the one-plane-per-drawing limitation.

Expressions are evaluated only in JS: `K.Expressions` (`constraints.js:5-34,190`) — safe parser, memoized dependency graph, cycle detection, ≤128 parameters; units scale via `P.MM` (`production.js:7`, `constraints.js:94`). Loop helpers exist (`Geo.closed/path`, `HATCH.loops`, `Production.associations()`, `K.Math.polygonArea/inside`, triangulate) but there is **no** nested-loop/self-intersection extractor. Generalizing to many sketches means: `production.sketches[]` with `{id,name,plane,parameters,constraints}`, an optional `sketchId` on entities, and threading `sketchId` through the state/validate/compile/solve/UI functions. Solver math itself does not change.

## 3. Tessellation and topology identity

`mesh.faces` are raw vertex-index triples; the `edges`/`faces` tables carry transient `enumerate()` indices (`kernel.py:185-190`) and `edgePolylines` have no ID. The UI selects topology by those indices (`src/kernel-ui.js:56-61,88-96`). Therefore the new `part/rebuild` response must add **stable per-body face/edge ids** derived from geometric fingerprints (surface/curve type, centroid, area/length, normal/axis, owning feature id) and re-bind references after every rebuild. InventCraft's `ShapeRef` (`inventcraft/naming.py:126-202,248-400`) provides the algorithm: capture fingerprint + role provenance; resolve by role → fingerprint → index only as last resort; emit a warning on fallback. Its rebuild cache (chained definition hash, rebuild from first changed feature), failure containment and volume-checked `unify_h()` are also worth porting *as ideas* (`document.py:1193-1361`, `kernel.py:2944-2988`). InventCraft is MIT, Copyright (c) 2026 SIA IITEG; if derived code is copied, add `THIRD-PARTY-NOTICES.md` with the full notice.

## 4. Fusion-style UI to reuse

The "guide" is `README.md:40-55` (no `docs/` Fusion guide; docs were deleted at `47cbabd`). Recent commits `7c1aea4 → dd24e43` added: theme switch, ribbon remap, browser tree, ViewCube + bottom bar, undo-history timeline, radial marking menu, docked Extrude panel.

- **Ribbon:** command tuples `src/ui.js:9-27`, legacy groups `:29-36`, Fusion remap `src/fusion-ui.js:34-79`, `tabOrder` `:87`, contextual tabs `:98-100`, icons `:7-23`; tooltips from `button()` (`ui.js:39`) consumed at `app.js:223-233`. New Sketch/Create/Modify groups go into the existing `U.groups.*` arrays.
- **Docked Extrude panel:** `extrudeDialog()` `app.js:1491-1494` → `attachCommandPanel()` `:1466-1490` builds `#modal.docked` with `cp-direction/cp-distance/cp-operation/cp-live`; `update()` recomputes `this.commandPreview` on every input (no explicit debounce; drawing coalesced by RAF `:656-670`), rendered by `previewGeometry()` `:3415`. OK currently calls `G.extrude` and adds mesh entities in a transaction (`:1463-1465`) — it must become a feature editor (new on OK, edit on timeline double-click).
- **Timeline:** `#timeline-items` (`index.html:44`), `refreshTimeline()` `app.js:440-445` from `doc.undoStack/redoStack`; `timelineDoubleClick()` `:473-479` explicitly says there is no feature tree. For part docs this widget must read the feature list (suppress/rollback/error/reorder/double-click); other docs keep undo history.
- **Browser tree:** `renderBrowserTree()` `app.js:480-507`; visibility/isolate/delete/rename actions `:537-548`, context menu `:549-561`. Add Bodies, Sketches, Work planes, Parameters sections using the existing row helpers.
- **Radial menu:** `showContextMenu()` `app.js:4128-4154`; when a tool is running the first radial item is already `finish-tool` — keep that rule and add part commands for the picked entity.
- **ViewCube/nav/theme:** `index.html:33`, `app.js:93,627-633`, tokens in `src/style.css:2-3`, docked panel CSS `:111-131` — reuse unchanged.

## 5. Files to change / add (by step)

| Step | Files | Work |
|---|---|---|
| 1 | add `tools/part_model.py`, `tools/part_worker.py`, `src/part-document.js`, `tests/part-model.test.py`, `tests/part-document.test.js`, `THIRD-PARTY-NOTICES.md`; edit `tools/serve.py`, `src/model.js` (version 3 + migration) | Feature list + parameters model, `part/rebuild` endpoint, deterministic rebuild cache, failure containment, volume-safe seam merge, stable ids; browser-side feature list/worker client |
| 2 | add `src/part-sketches.js`, `tests/part-sketches.*`; edit `src/constraints.js`, `src/constraints-ui.js`, `src/production.js` (minimally) | Many sketches/planes, profile extraction, project geometry, dimension → parameter |
| 3 | extend `tools/part_model.py`, add `src/part-panel.js`; edit `src/app.js`, `src/ui.js`, `src/fusion-ui.js` | Extrude/Revolve/Hole/Fillet/Chamfer/Shell/Pattern/Mirror/Work plane; generalize docked panel with debounced live preview; new ribbon groups; boolean/multi-body rules |
| 4 | extend `tools/part_model.py`, `tests/part-naming.test.py` | ShapeRef fingerprints + rebind + lost-reference errors |
| 5 | edit `src/app.js`, `src/style.css`, `index.html` (minimal), browser tests | Feature-driven timeline, tree branches, radial part commands, parameters dialog, undo integration |
| 6 | edit `src/model.js`, `src/exchange.js`, `src/kernel-ui.js`; add persistence/interop tests | `.kcad` version 3 migration, STEP/STL export, offline read-only with cached mesh |
| Docs | `docs/PART-MODELING.md`, `README.md`, `previews/` | Workflow, naming, limits and honest README section |

Rules kept throughout: all rebuild logic in the Python worker; only feature-list editing, display and selection in the browser; shared files touched only where the 3D work requires it; `python3 tools/verify.py` (via `.venv\Scripts\python.exe` locally, where CadQuery is installed) after each step, with a commit.
