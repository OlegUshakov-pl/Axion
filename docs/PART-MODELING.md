# Parametric part modeling (Steps 0–6)

## What works

A part is an ordered list of features rebuilt from scratch by the local Python
worker (`tools/part_worker.py`, engine in `tools/part_model.py`). The browser
edits only JSON: `src/part-document.js`, `src/part-sketches.js` and
`src/part-ui.js`; all B-rep work runs in `tools/part_model.py` and
`tools/part_sketch.py` through CadQuery/OpenCascade.

- Start with `PART NEW`. Draw closed profiles with the existing 2D tools, select
  them and run `PART EXTRUDE`: the selection is saved as a sketch on the current
  UCS plane and becomes an editable feature. `PART SKETCH` also creates an empty
  sketch on a plane.
- Sketch planes: `XY`, `XZ`, `YZ`, an explicit work plane, or a planar face of the
  current body (stored by fingerprint, so it follows a resize). Sketches are
  solved with the existing solver: `PartDocument.solveSketch()` gives each sketch
  its own saved plane without changing solver math.
- Features: `box`, `extrude`, `cut`, `revolve`, `sweep`, `loft`, `hole`
  (simple / counterbore / countersink), `fillet`, `chamfer`, `shell`,
  `rectangular` and `circular` `pattern`, `mirror`, `workplane`, `workaxis`.
  Boolean choices on later solids
  are `new`, `join`, `cut`, `intersect`; the first solid has no boolean choice.
  A cut is applied to the body the tool actually meets; a modifier uses the
  body that owns the referenced topology.
- The docked command panel (right side) is shared with the existing Extrude
  panel pattern: fields, a debounced live preview (translucent native body),
  OK/Cancel. Editing is available by double-clicking a timeline entry. The
  timeline is driven by the feature list for part documents and by undo history
  for every other document; the browser tree adds Bodies, Sketches, Work planes
  and Parameters sections. `PART UNDO` / `PART REDO` undo a feature-list edit.
- Dimensions: `PartDocument.dimension()` gives each dimensional constraint a
  named part parameter `d1`, `d2`, …; the worker also hoists any numeric
  constraint value into such a parameter. Parameters are editable in
  `PART PARAMETERS` and can be used in expressions (`K.Expressions` grammar in
  the browser, identical bounded parser in Python).
- Rebuild: chained per-feature hashes cache built states on disk and in memory;
  after an edit only the suffix from the first changed feature is rebuilt.
  A failing feature is reported with its error and skipped; later features
  continue on the last good body. Coplanar face unification after Join is
  reverted if the solid volume changes.

## Persistent naming

`tools/part_model.py` stores for every face and edge: surface/curve type,
centroid, area/length, axis/normal, position inside the body bounding box, the
owning feature id and a role string (`<feature id>:face|edge`), plus a short
stable id derived from the fingerprint; owner/role uses the stable feature
`id`, never editable feature display name. A feature reference stores the id,
fingerprint, owner, roles and the last known index. Rebinding order is:
id → tolerant fingerprint/owner/role match → index only as a last resort. If no
match is found the feature fails with an error naming the lost reference
instead of silently rounding an index. Tests cover a plate resize 60 → 100 and
inserting a feature earlier in the tree while keeping fillets and a
sketch-on-face attachment, plus sweep/loft sketch references after resize and
feature insertion.

## Persistence and exchange

`.kcad` projects are written as version 3 and include `part` when the document
is a part. Version 1 and 2 projects still load (without a part). Rebuilt bodies
are ordinary native `MESH` entities with an OCCT B-rep, so the existing Solids
`STEP / IGES / STL` export commands work on them. Without the local server a
saved part opens read-only with its cached display mesh; rebuild requires the
local kernel.

## Known limits

- `PART SKETCH` opens a dedicated editor: add rectangle/circle/line/point
  entities in local plane coordinates, add constraints, name dimensions as
  `dN`, solve with the existing planar solver and apply. `PART EDIT SKETCH`
  reopens it, and `PART EXTRUDE` can use the saved sketch directly without
  selecting drawing entities. ARC entities are supported by the engine but not
  yet by the editor's add buttons.
- Face highlighting uses the exact triangle-to-face map produced by the OCCT
  tessellation and applies only to native part bodies (not to imported generic
  meshes). Edge and vertex filters pick the nearest displayed edge/vertex of
  that body; topology references can also be typed as ids or indices.
- Sweep (`PART SWEEP`) sweeps a closed profile along a path sketch; loft
  (`PART LOFT`) builds through at least two ordered sketch profiles with
  `ruled`/`closed` options. Both reuse the same parameter expressions and
  `new/join/cut/intersect` operation as other native part features.
- Threads, sheet metal, CAM, FEA and assembly features are out of scope; the
  separate native-solid and mesh tools remain available.
- The radial marking menu adds part commands to the text list; radial items are
  unchanged apart from the existing first-item-OK rule while a tool runs.
- InventCraft (MIT) ideas for naming, prefix caching and failure containment are
  credited in `THIRD-PARTY-NOTICES.md`.

## Document types (.kcad v4)

A Part is a document type (doc.type === 'part'), created with File > New > Part (Ctrl+N,P). .kcad **version 4** stores documentType; version 1/2/3 files open with migration (feature history → part, assembly constraints → assembly, else drawing2d). A part always has an Origin (see below) and an empty feature timeline at creation.

## Origin / 0,0,0 (Task 2)

Every Part and Assembly has an Origin: Planes XY (Z=0), XZ (Y=0), YZ (X=0); Axes X/Y/Z; Center 0,0,0 (grounded, cannot be deleted). Origin in part.origin / doc.origin; .kcad persists it. Browser Origin folder with visible eyes; not deletable. Origin triad bottom-left (X red / Y green / Z blue + 0,0,0); 100x100 mm translucent planes; on a new part visible, auto-hidden once after first solid, Show restores. Double-click a plane = New Sketch; right-click = New Sketch / Visible / Edit Plane. Hover sync browser <-> 3D. Every sketch bound to a plane: sketch.origin, sketch.normal, sketch.plane; entering a sketch does Look At. Status bar world X,Y,Z + sketch U,V. renderer.js and WebGPU/Canvas unchanged; Origin rendered additively on existing overlay.

## Plane picker: one of three origin planes (TASK-3)

After `New Part` the user must explicitly choose one of three origin planes — no silent default. The three planes are documented once and used consistently everywhere:

- `XY` — Front / Top in Axion convention; normal `+Z`, x=`+X`, y=`+Y`
- `YZ` — normal `+X`, x=`+Y`, y=`+Z`
- `XZ` — normal `+Y`, x=`+X`, y=`-Z` (right-handed)

The single `PartPlanePicker` component (`web/src/part-plane-picker.js`) is used in all entry points: ribbon `Create Sketch`, right-click in empty viewport (Model Mode), click on a plane in viewport, and click on a plane in Browser (Origin → XY / YZ / XZ). The chosen plane is highlighted in the viewport *before* confirm, and is visible everywhere after: sketch header `Sketch1 on XY`, Browser `Sketch1 (XY)`, Properties `Plane: XY`.

Plane data is stored in `document.json` as `plane.type = origin_xy | origin_yz | origin_xz` plus `origin`, `normal`, `x_axis`, `y_axis`. Save → Close → Reopen restores the same plane. Changing the plane after geometry was added is disabled with the reason `Plane cannot be changed after geometry was added in this task` (geometry is never silently moved).

**Acceptance (regression):** create 3 different parts, one on each plane, extrude each. All three must look correct, not all built on XY.
