# Part sketch workflow (TASK-3 Phase 5)

Inventor-style part sketching in the **Model** workspace, **additive**. The
**Drawing** workspace and its tools are unchanged; the native kernel stays
optional. UI English.

See analysis `docs/SKETCH-WORKFLOW-ANALYSIS.md`, shortcuts
`docs/SKETCH-SHORTCUTS.md`, feature history `docs/FEATURE-HISTORY.md`,
part modeling `docs/PART-MODELING.md`.

## Modes

- **Model idle** vs **sketch mode** (`K.PartSketchMode.SketchMode`; mirrored in
  `axion.core.sketch.SketchSession`). Canonical commands: **`sketch.start`**
  (a.k.a. `part-create-sketch`, Start Sketch / Create Sketch) → pick plane /
  planar face → **Look At** → draw → **`sketch.finish`** (a.k.a.
  `part-finish-sketch`, **Finish Sketch**, ribbon + right-click menu + F6). 
  **`sketch.edit`** (a.k.a. `part-edit-sketch`, Edit Sketch, double-click a
  sketch in Browser/Timeline) re-enters + restores view. **ESC** cancels
  command / clears selection / (sketch-mode) cancels current sketch command.
  Not-sketch geometry dimmed / non-pickable except projected reference
  (`pickable`). 
- **Sketch is a feature**: creating a sketch adds a `{type:'sketch'}` 
  construction feature to `part.features` in the same undo step; it appears in
  Browser + Timeline and can be suppressed/reordered-within-limits/edited/
  deleted. **Consumed sketches stay visible** and consumers reference them by
  id (`params.sketch`); nothing is silently nested. **Finish Sketch** runs
  `finishSketchRecompute`, which rebuilds dependent features and marks a lost
  profile `error` instead of deleting it.
- **Contextual `PART SKETCH` ribbon**: Create / Modify / Constrain / Pattern /
  Format + **Finish Sketch** (green check); `FINISH SKETCH` unchanged for 2D.
- **Model browser** `renderBrowserTree` + `partitionBrowser`: **Origin**,
  Sketches, Features, Work features, Parameters; eye; context menu.

## Origin & planes

- **Origin** synthetic `{planes xy/xz/yz, axes x/y/z, center}`; `originFrames`.
- **XY→+Z, YZ→+X, XZ→+Y** (`xz`: x=+X, local-Y=−Z, right-handed). `xz` not `XC`.
- **Sketch plane frame** `{origin,x,y}` (`P.frame`; `K.PartSketchMode.
  explicitFrame`; `tools/part_sketch.plane_frame`). kinds `xy|xz|yz`,
  `workplane`/`explicit`, **`face`** (+`reversed`); `planeFromFace` requires
  `geomType=='PLANE'`; face sketch `origin/x/y` snapshot + kernel re-resolve.
- **Sketch on face**: `{type:'face', body, face:{id,index,fingerprint}, reversed,
  origin,x,y}`. **No persistent topological naming**; `resolve_refs` →
  `status:'error'` on lost reference; **warn, don't silently rebind**.
- **Work features** reuse `workplane`/`workaxis` feature types (+ construction);
  `workpoint` optional not added.

## Plane persistence in `document.json` (TASK-3)

Every sketch plane is persisted in `document.json`, not only in JS state:
`plane.type = origin_xy | origin_yz | origin_xz`, plus `origin`, `normal`,
`x_axis`, `y_axis`. Save → Close → Reopen restores the same plane (verified by
`test_origin_planes_document_json_round_trip`). Unknown fields are ignored on
load; `schemaVersion=1` unchanged (additive fields only).

## Snaps / inference (`K.PartSketchDraw`)

`snapOnPlane(camera,screen,plane,sketch,opts)`; **ray∩plane**; **local 2D↔
world 3D**. `endpoint midpoint center intersection nearest perpendicular tangent
quadrant origin grid alignment angle length`; `DEFAULT_SETTINGS`; `snapPixels`;
`Shift` temporary disable; `temporaryDisable`; priority; screen-space. 
**Auto-constraints** `inferConstraints`: origin→`fixed[0,0]`, snapped endpoint/
midpoint/intersection→`coincident`, center→`concentric`, near H/V→`horizontal`/
`vertical`; valid `K.Constraints` anchors; `autoConstraints`. **Construction +
reference** `construction`; dashed; **ignored for profiles**; **origin + axes
always snappable**. **Dynamic input** `applyDynamic` + `#dynamic-input`.

## Constraints & dimensions (`K.Constraints` + `K.PartSketchConstrain`)

**21 + `smooth`(G2).** Geometric: Coincident Collinear Concentric Fix
(`fixed`/`fix-entity`) Parallel Perpendicular Horizontal Vertical Tangent
Smooth Symmetric Equal. Dimensional (`DIMENSIONAL`): `distance distance-x
distance-y radius diameter angle`. **`D` General Dimension** infers type from
selection; click-place; type value `Enter`; **driving default; `driving:false`
driven reference**; **`K.Expressions` + named `dN` + `K.Expressions.parameters`
+ `part.parameters`**; `hoist_dimensions`. **Bounded safe parser**; no eval. 
**Status** `sketchStatus`: `fully-constrained`/`under-constrained`/`failed-
to-converge`/`inactive`; **Fully constrained** / **Under-constrained: N DOF**;
`conflicts`; `redundantEquations`; `driven`; (DOF coloring hook). **Solver** LM
damped least squares (`src/constraints.js`, `tools/part_model.py` mirror). 
**Drag-with-solver** `dragPoint`: `solveSketch(apply:false)` **before commit**;
**conflicting/over-constraining rejected**; one `doc.transaction`. 
**Project Geometry** `addProjected` (`edge|face`; `construction` reference;
`stale`; linked `projected_geometry`; **Project Cut Edges** `section` kernel);
origin projected/snappable. **glyphs** + `constraintList` + `deleteConstraint`.
**`K.Constraints.enforce` on `doc`; `part.solveSketch`.**

## Profiles (`K.PartSketchFeatures` + `tools/part_sketch.py`)

`detectProfiles` / `extract_profiles` / **`extract_profiles_regions`**:
**closed loops, nested holes, regions between crossing lines**; **construction +
reference ignored**; hover pick hook; `profileRef {sketch,profile,center_u,
center_v}`. **`extract_profiles_regions`** OCCT `BOPAlgo`+`BRepAlgoAPI_Splitter`
**Adapted from Artis-98/inventcraft (MIT)**. `apply_feature` uses
`profiles_for`→`extract_profiles` (`extract_profiles_regions` available; see
limitations).

## Features (reuse existing; no new types)

`extrude cut revolve hole fillet chamfer shell pattern mirror sweep loft
workplane workaxis sketch`. **`part-extrude-sketch`/`part-extrude`.** 
- **Extrude**: multi-profile; **direction** `one|both|symmetric|two-distances`;
  **output** `new|join|cut|intersect`; **taper**; `distance2`; **extents**
  `distance|to-next|through-all` (`to-next`/`through-all` partial); `vector`;
  **live preview** `part-ui` + `apply_feature`. 
- **Revolve**: `angle`; `axisStart`/`axisEnd`/`axis`; reversed; output. 
- **Hole/Fillet/Chamfer/Shell/Pattern/Mirror**: `apply_feature` + `resolve_refs`
  (`id`→fingerprint→index; `Lost … reference` error); not new feature types. 
- **`addFeature`** `part.add`+`partRebuild`, **one undo**, no nested
  `doc.transaction`, **`N.checked` + invalid rejected before commit**;
  per-feature `status:'error'`. 

## Sketch-feature link

Editing a sketch + Finish recomputes **dependents in one undo** (`addFeature`;
chained-hash `_sketch` cache; `apply_feature`). `dependents`. **Profile no
longer exists after edit → `status:'error'` + clear message, not silently
deleted.** `part-constraint-*` etc one `doc.transaction`. 

## Persistence

`.kcad` `kestrel-cad` **v3** written; **v1/v2/v3 load**. `part.version=1`.
**Optional additions** (all optional; old files load): `part.origin`, 
`part.sketches[].construction`, `.reference`, `.stale`, `.driving`, `.smooth`,
`projected`, `profileRef`, `origin`, `reversed`, `direction`, `distance2`,
`taper`, `extent`, `driven`, `driving`. `partRebuild`. `K.validate`.

## Kernel optional (hard rule 4 + Phase 5.6)

**No Drawing changes; no CDN; no new frameworks; `Axion.html` standalone
offline** (`python3 tools/build.py`). **Sketching + planes + constraints +
dimensions work WITHOUT kernel.** **Creating solids needs OpenCascade
(`python3 tools/serve.py`, `requirements-kernel.txt`, `cadquery==2.8.0`); else
clear `kernel unavailable`.** `K.Kernel.request` requires localhost; file://
→ `kernel unavailable`. `partRebuild`. saved bodies viewable; `part_worker`
`ImportError` → `Optional OpenCascade engine is not installed…`. **STEP** etc
existing native kernel; not offline.

## Limitations (honest)

- Not full Inventor: no `Smooth` full multi-curve G2/flip; `Smooth`=coincident+
  tangent+equal-curvature. driven partial. `to-next`/`through-all` partial. 
  in-viewport full modify toolset partial. glyph pixel rendering partial. 
  `apply_feature` `profiles_for`→`extract_profiles` (regions fn available). 
  `app.part`/`part.result` sync partial. `projected` snappable/profile partial. 
  `stale`. **No persistent topological naming** beyond existing fingerprints. 
  **No `workpoint`.** `part-*` no `doc.part` for non-part. (See Phase reports.)

## Tests

`python3 tools/verify.py [--previews]` (CadQuery + `CHROMIUM_PATH` +
`PYTHONUTF8=1`; `.venv`; **before vs after TASK-3**: 1754/0/90 → **1794+/0**).
`tests/part-sketch-{mode,draw,constrain,features}.test.js`,
`tests/part-sketch*.test.py`, `tests/part-*`, `tests/constraints*`. 
`python3 tools/build.py`; standalone double-click `Axion.html`.
`inventcraft/` read-only; **`Adapted from Artis-98/inventcraft (MIT)`**;
`THIRD-PARTY-NOTICES.md`. 

## `Axion.html`

`python3 tools/build.py`. Offline standalone; **no server**: planes+sketches+
constraints+dimensions work; **creating solids shows `kernel unavailable`.**
